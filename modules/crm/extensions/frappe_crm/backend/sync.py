"""
Der Abgleich zwischen dem CRM und Frappe CRM. **Die WebSuite fuehrt.**

**WebSuite → Frappe CRM** (`push`): Organisationen werden *CRM Organization*, Kontakte *Contact*
(an ihrer Organisation), und jede Organisation bekommt **einen** *CRM Deal* (seit CRM 0.9, vorher einer
je Lead) - mit ihrem Status, Ansprechpartner und zustaendig; die Status der WebSuite sind die Pipeline.
Geschickt wird, was sich seit dem letzten Mal geaendert hat (`updated_at`), in Stuecken, die
Organisation immer vor ihren Kontakten und ihrem Deal. Sofort nach dem Speichern ueber die Warteschlange, sonst mit
dem Zeitplan - der faengt auch auf, was ohne Signal kam (Einlesen aus NocoDB).

**Frappe CRM → WebSuite** (`pull_deals`): nur der Status. Wer einen Deal in der Pipeline von
Frappe CRM verschiebt, aendert den Status der Organisation hier - mit Eintrag in der Chronik. Alles
andere, was drueben geaendert wird, ueberschreibt der naechste Abgleich.
"""

from __future__ import annotations

import html
import logging
import re
import time
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from core.backend.platform import connections
from modules.crm.public import ORGANIZATION_STATUSES, changed_records, record_export, set_organization_status

from .frappecrm import Duplicate, FrappeCrm, FrappeCrmError, Rejected
from .models import FrappeCrmSettings, Outbox, RecordRef
from core.backend.i18n import tr

log = logging.getLogger(__name__)

ORDER = ("organization", "contact", "deal", "activity")
#: `lead`: nur noch zum Loeschen der Deals alter Leads (Migration `0003`).
DOCTYPES = {"organization": "CRM Organization", "contact": "Contact", "deal": "CRM Deal", "activity": "FCRM Note",
            "lead": "CRM Deal"}
#: Woher ein Satz kommt: der Deal ist die Organisation mit ihrem Stand (`record_export("organization")`).
SOURCE = {"deal": "organization"}
#: Warum ein Anruf nicht durchging - wie in der Chronik des CRM.
NOT_REACHED = {"voicemail": "Mailbox", "busy": "besetzt", "wrong_number": "falsche Nummer", "call_later": "später anrufen"}
TYPES = {"call": "Anruf", "email": "E-Mail", "note": "Notiz"}
#: So viele Saetze je Art und Lauf - der Rest kommt beim naechsten.
BATCH = 300
#: So lange darf ein Lauf schicken, dann ist Schluss bis zum naechsten.
BUDGET_SECONDS = 90

#: Art des Status in Frappe CRM (bestimmt, was „gewonnen“ und „verloren“ ist).
STATUS_TYPE = {
    "lead": "Open", "kunde": "Won", "partner": "On Hold",
    "unqualifiziert": "Lost", "gekuendigt": "Lost", "doppelt": "Lost", "defekt": "Lost",
}
COLORS = {"Open": "gray", "Ongoing": "blue", "On Hold": "amber", "Won": "green", "Lost": "red"}
LABELS = dict(ORGANIZATION_STATUSES)
#: Felder vom Typ „Data“ in Frappe fassen 140 Zeichen.
DATA = 140
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _data(value: str) -> str:
    return (value or "").strip()[:DATA]


def _name(value: str) -> str:
    """Ein Name, wie Frappe ihn nimmt: ohne `<` und `>` (sonst `NameError`), hoechstens 140 Zeichen."""
    return _data((value or "").replace("<", "(").replace(">", ")"))


def _website(value: str) -> str:
    """Eine Website, wie Frappe sie nimmt - sonst keine (etwa eine lange Weiterleitung von Google)."""
    value = (value or "").strip()
    if not value.lower().startswith(("http://", "https://", "www.")) or len(value) > DATA:
        return ""
    return value


def _email(value: str) -> str:
    """Eine Adresse, wie Frappe sie nimmt: nur ASCII. Umlaute in der Domain gehen als Punycode
    (`bäckerei-müller.de` → `xn--…`); vor dem `@` lassen sie sich nicht umschreiben - dann keine."""
    value = (value or "").strip()
    if not EMAIL_RE.match(value):
        return ""
    local, _, domain = value.rpartition("@")
    try:
        domain = domain.encode("idna").decode("ascii")
    except UnicodeError:
        return ""
    value = f"{local}@{domain}"
    return value if value.isascii() and len(value) <= DATA else ""
BY_LABEL = {label: value for value, label in ORGANIZATION_STATUSES}


def export(kind: str, record_id) -> dict | None:
    """Ein Satz, wie er hinuebergeht - ein alter Lead (`lead`) gibt es nicht mehr: `None`, also loeschen."""
    if kind == "lead":
        return None
    return record_export(SOURCE.get(kind, kind), record_id)


def client(settings: FrappeCrmSettings) -> FrappeCrm:
    connection = connections.get(settings.connection_id, "frappe")
    if connection is None:
        raise FrappeCrmError(tr("Keine Verbindung zu Frappe CRM gewählt."))
    return FrappeCrm.for_connection(connection)


def ensure_statuses(crm: FrappeCrm) -> int:
    """Die Status der WebSuite als Pipeline in Frappe CRM, dazu je verlorenem Status ein Verlustgrund."""
    have = {row["name"] for row in crm.list("CRM Deal Status")}
    reasons = {row["name"] for row in crm.list("CRM Lost Reason")}
    added = 0
    for position, (value, label) in enumerate(ORGANIZATION_STATUSES, start=1):
        kind = STATUS_TYPE.get(value, "Ongoing")
        if label not in have:
            crm.insert("CRM Deal Status", {"deal_status": label, "type": kind, "position": position,
                                           "color": COLORS[kind]})
            added += 1
        if kind == "Lost" and label not in reasons:
            crm.insert("CRM Lost Reason", {"lost_reason": label})
    return added


# --- Einzelne Saetze -----------------------------------------------------------------


def _ref(kind: str, record_id) -> RecordRef | None:
    return RecordRef.objects.filter(kind=kind, record_id=record_id).first()


def _remember(kind: str, data: dict, name: str, **extra) -> None:
    RecordRef.objects.update_or_create(kind=kind, record_id=data["id"], defaults={
        "remote_name": name, "pushed_updated_at": data["updated_at"], **extra})


def _organization_name(crm: FrappeCrm, organization_id: str) -> str:
    """Der Name der Organisation drueben - ist sie noch nicht dort, wird sie jetzt geschickt."""
    ref = _ref("organization", organization_id)
    if ref is None:
        data = record_export("organization", organization_id)
        if data is None:
            raise FrappeCrmError(tr("Die Organisation gibt es nicht mehr."))
        push_organization(crm, data)
        ref = _ref("organization", organization_id)
    return ref.remote_name


def push_organization(crm: FrappeCrm, data: dict) -> None:
    values = {"website": _website(data["website"])}
    ref = _ref("organization", data["id"])
    if ref is not None and crm.exists("CRM Organization", ref.remote_name):
        if ref.remote_name not in (_name(data["name"]), f"{_name(data['name'])[:DATA - 12]} ({data['display_id']})"):
            ref.remote_name = _rename(crm, ref.remote_name, data)
        crm.update("CRM Organization", ref.remote_name, values)
        _remember("organization", data, ref.remote_name)
        return
    plain = _name(data["name"]) or data["display_id"] or "Organisation"
    # Erst der Name, dann mit Kennung - zwei Organisationen hier koennen gleich heissen.
    for name in (plain, f"{plain[:DATA - 12]} ({data['display_id']})"):
        try:
            created = crm.insert("CRM Organization", {"organization_name": name, **values})
            _remember("organization", data, str(created.get("name") or name))
            return
        except Duplicate:
            # Drueben gibt es sie schon. Gehoert sie keiner anderen Organisation von hier, ist es
            # dieselbe (etwa ein Frappe CRM, das schon Daten hatte): uebernehmen.
            if not RecordRef.objects.filter(kind="organization", remote_name=name).exists():
                crm.update("CRM Organization", name, values)
                _remember("organization", data, name)
                return
    raise FrappeCrmError(tr("Für „{plain}“ ist in Frappe CRM kein freier Name mehr.", plain=plain))


def _rename(crm: FrappeCrm, old: str, data: dict) -> str:
    """Hier umbenannt: drueben auch - geht der Name nicht, mit Kennung."""
    for new in (_name(data["name"]), f"{_name(data['name'])[:DATA - 12]} ({data['display_id']})"):
        try:
            crm._call("POST", "/api/method/frappe.client.rename_doc",
                      body={"doctype": "CRM Organization", "old_name": old, "new_name": new})
            return new
        except Duplicate:
            continue
        except FrappeCrmError:
            break
    return old


def push_contact(crm: FrappeCrm, data: dict) -> None:
    email = _email(data["email"])
    first = data["first_name"] or data["last_name"] or email or "Kontakt"
    values = {
        "first_name": _data(first), "last_name": _data(data["last_name"]) if data["first_name"] else "",
        "designation": _data(data["role"]), "company_name": _organization_name(crm, data["organization_id"]),
        "email_ids": [{"email_id": email, "is_primary": 1}] if email else [],
        "phone_nos": [{"phone": data["phone"], "is_primary_phone": 1}] if data["phone"] else [],
    }
    ref = _ref("contact", data["id"])
    if ref is not None and crm.exists("Contact", ref.remote_name):
        crm.update("Contact", ref.remote_name, values)
        _remember("contact", data, ref.remote_name)
        return
    created = crm.insert("Contact", values)
    _remember("contact", data, str(created["name"]))


def deal_values(crm: FrappeCrm, data: dict) -> dict:
    """Der Deal einer Organisation: `data` ist sie selbst (`record_export("organization")`)."""
    label = LABELS.get(data["status"], data["status"])
    values = {"organization": _organization_name(crm, data["id"]), "status": label}
    values["lost_reason"] = label if STATUS_TYPE.get(data["status"]) == "Lost" else ""
    # Wer fuer die Organisation zustaendig ist, ist drueben Deal-Owner - wenn es dort ein Konto mit derselben E-Mail gibt
    # (mit der Anmeldung ueber Libre Workspace sind es dieselben Konten).
    owner = data.get("assigned_to_email") or ""
    values["deal_owner"] = crm.user_named(owner) if owner else ""
    if data["contact_id"]:
        contact = _ref("contact", data["contact_id"])
        if contact is None:
            exported = record_export("contact", data["contact_id"])
            if exported:
                try:
                    push_contact(crm, exported)
                except Rejected as error:  # der Deal geht trotzdem - ohne Kontakt
                    log.info("Kontakt %s abgelehnt, Deal ohne Kontakt: %s", data["contact_id"], error)
                contact = _ref("contact", data["contact_id"])
        if contact is not None:
            values["contacts"] = [{"contact": contact.remote_name, "is_primary": 1}]
    return values


def push_deal(crm: FrappeCrm, data: dict) -> None:
    values = deal_values(crm, data)
    ref = _ref("deal", data["id"])
    if ref is not None and crm.exists("CRM Deal", ref.remote_name):
        crm.update("CRM Deal", ref.remote_name, values)
        _remember("deal", data, ref.remote_name, pushed_status=data["status"])
        return
    created = crm.insert("CRM Deal", values)
    _remember("deal", data, str(created["name"]), pushed_status=data["status"])


def note_title(data: dict) -> str:
    """„Anruf · erreicht · Termin vereinbart“, „E-Mail: Angebot“, „Notiz“."""
    parts = [TYPES.get(data["type"], "Notiz")]
    if data["type"] == "call":
        if data["call_type"]:
            parts.append(data["call_type"])
        if data["reached"] is True:
            parts.append("erreicht")
        elif data["reached"] is False:
            parts.append("nicht erreicht" + (f" ({NOT_REACHED[data['not_reached_reason']]})"
                                             if data["not_reached_reason"] in NOT_REACHED else ""))
        if data["appointment"]:
            parts.append("Termin vereinbart")
    title = " · ".join(parts)
    if data["type"] != "call" and data["summary"]:
        title += f": {data['summary']}"
    return _data(title)


def note_content(data: dict) -> str:
    """Was in der Chronik steht, als HTML - mit Datum und Autor, weil die Notiz drueben jetzt entsteht."""
    when = datetime.fromisoformat(data["occurred_at"]).astimezone().strftime("%d.%m.%Y %H:%M")
    lines = [f"<p><em>{html.escape(when)}{' · ' + html.escape(data['author']) if data['author'] else ''} · aus der WebSuite</em></p>"]
    if data["type"] == "call" and data["summary"]:
        lines.append(f"<p>{html.escape(data['summary'])}</p>")
    if data["notes"]:
        lines.append("<p>" + html.escape(data["notes"]).replace(chr(10), "<br>") + "</p>")
    facts = []
    if data["script"]:
        facts.append(f"Skript: {data['script']}")
    if data["duration_seconds"]:
        minutes, seconds = divmod(int(data["duration_seconds"]), 60)
        facts.append(f"Dauer: {minutes}:{seconds:02d}")
    if data["outcomes"]:
        facts.append("Ergebnisse: " + ", ".join(str(o) for o in data["outcomes"]))
    if facts:
        lines.append("<p>" + "<br>".join(html.escape(f) for f in facts) + "</p>")
    return "".join(lines)


def push_activity(crm: FrappeCrm, data: dict) -> None:
    """Eine Aktivitaet wird eine Notiz am Deal ihrer Organisation (Frappe CRM zeigt Notizen nur an Deals)."""
    deal = _ref("deal", data["organization_id"])
    if deal is None:
        exported = export("deal", data["organization_id"])
        if exported is None:
            return
        push_deal(crm, exported)
        deal = _ref("deal", data["organization_id"])
    values = {"title": note_title(data), "content": note_content(data),
              "reference_doctype": "CRM Deal", "reference_docname": deal.remote_name}
    ref = _ref("activity", data["id"])
    if ref is not None and crm.exists("FCRM Note", ref.remote_name):
        crm.update("FCRM Note", ref.remote_name, values)
        _remember("activity", data, ref.remote_name)
        return
    created = crm.insert("FCRM Note", values)
    _remember("activity", data, str(created["name"]))


PUSH = {"organization": push_organization, "contact": push_contact, "deal": push_deal, "activity": push_activity}


def push_one(crm: FrappeCrm, kind: str, record_id, deleted: bool = False) -> None:
    ref = _ref(kind, record_id)
    data = None if deleted else export(kind, record_id)
    if data is None:  # hier geloescht: drueben auch
        if ref is not None:
            try:
                crm.delete(DOCTYPES[kind], ref.remote_name)
            except FrappeCrmError as error:  # etwa noch verknuepft - dann bleibt er drueben
                log.info("%s %s bleibt in Frappe CRM: %s", kind, ref.remote_name, error)
            ref.delete()
        return
    if ref is not None and ref.pushed_updated_at == data["updated_at"]:
        return  # unveraendert
    PUSH[kind](crm, data)


# --- Warteschlange und Lauf ------------------------------------------------------------


#: So oft wird ein abgelehnter Satz noch einmal versucht - danach erst wieder, wenn er sich aendert.
RETRIES = 3


def enqueue(kind: str, record_id, deleted: bool = False, flush: bool = True) -> None:
    """In die Warteschlange - ein geaenderter Satz faengt wieder bei null an, auch wenn er abgelehnt war.
    `flush=False`: ohne eigenes Schicken nach dem Speichern - etwa der Deal, der mit seiner Organisation kommt
    (sonst liefe die Warteschlange zweimal, und ein Fehler zaehlte doppelt)."""
    Outbox.objects.update_or_create(kind=kind, record_id=record_id,
                                    defaults={"deleted": deleted, "attempts": 0, "last_error": ""})
    if flush:
        transaction.on_commit(_flush_quietly)


def _flush_quietly() -> None:
    try:
        settings = FrappeCrmSettings.load()
        if settings.ready:
            flush(client(settings))
    except FrappeCrmError as error:
        log.warning("Frappe CRM nicht erreicht, bleibt in der Warteschlange: %s", error)


def _rejected(report: dict, kind: str, record_id, error: Rejected) -> None:
    """Ein Satz, den Frappe ablehnt, haelt den Abgleich nicht auf - gezaehlt (einmal je Lauf), mit Grund fuer
    die Einstellungen."""
    # Der Deal ist seine Organisation (`SOURCE`): lehnt Frappe sie ab, zaehlt das einmal.
    seen = report.setdefault("_seen", set())
    key = (SOURCE.get(kind, kind), str(record_id))
    if key in seen:
        return
    seen.add(key)
    report["rejected"] = report.get("rejected", 0) + 1
    examples = report.setdefault("examples", [])
    if len(examples) < 5:
        exported = export(kind, record_id) or {}
        examples.append({"kind": kind, "id": str(record_id), "display_id": exported.get("display_id", ""),
                         "name": exported.get("name") or exported.get("title") or "", "error": str(error)[:200]})
    log.info("Frappe CRM lehnt %s %s ab: %s", kind, record_id, error)


def flush(crm: FrappeCrm, report: dict | None = None) -> int:
    """
    Die Warteschlange - Organisationen zuerst; ist Frappe nicht erreichbar, Schluss, der Rest bleibt.
    Geloeschtes vorweg und umgekehrt (Deal und Kontakte vor ihrer Organisation): Frappe loescht keine
    Organisation, auf die noch ein Deal zeigt.
    """
    report = {} if report is None else report
    done = 0

    def order(item):
        position = ORDER.index(item.kind) if item.kind in ORDER else len(ORDER)
        return (0, -position, item.created_at) if item.deleted else (1, position, item.created_at)

    items = sorted(Outbox.objects.filter(attempts__lt=RETRIES), key=order)
    for item in items:
        try:
            push_one(crm, item.kind, item.record_id, item.deleted)
        except Rejected as error:
            # Bleibt liegen und wird beim naechsten Lauf noch einmal versucht (hoechstens RETRIES Mal).
            _rejected(report, item.kind, item.record_id, error)
            Outbox.objects.filter(pk=item.pk).update(attempts=item.attempts + 1, last_error=str(error)[:300])
            continue
        except FrappeCrmError as error:
            Outbox.objects.filter(pk=item.pk).update(attempts=item.attempts + 1, last_error=str(error)[:300])
            raise
        item.delete()
        done += 1
    return done


def push_changed(crm: FrappeCrm, settings: FrappeCrmSettings, deadline: float, report: dict | None = None) -> dict:
    """Was seit dem letzten Lauf geaendert wurde, je Art in Stuecken - bis die Zeit um ist."""
    report = {} if report is None else report
    sent = {kind: 0 for kind in ORDER}
    until = dict(settings.pushed_until or {})
    for kind in ORDER:
        while time.monotonic() < deadline:
            rows = changed_records(SOURCE.get(kind, kind), since=until.get(kind) or None, limit=BATCH)
            for data in rows:
                try:
                    push_one(crm, kind, data["id"])
                except Rejected as error:
                    _rejected(report, kind, data["id"], error)
                    # In die Warteschlange - so wird er noch einmal versucht, nachdem der Abgleich weiterzog.
                    Outbox.objects.update_or_create(kind=kind, record_id=data["id"], defaults={
                        "deleted": False, "attempts": 1, "last_error": str(error)[:300]})
                until[kind] = data["updated_at"]
                sent[kind] += 1
                if time.monotonic() >= deadline:
                    break
            FrappeCrmSettings.objects.filter(pk=settings.pk).update(pushed_until=until)
            if len(rows) < BATCH:
                break
        if time.monotonic() >= deadline:
            break  # eine Art vor der naechsten fertig - Kontakte brauchen ihre Organisation
    settings.pushed_until = until
    return sent


def pull_deals(crm: FrappeCrm, settings: FrappeCrmSettings) -> int:
    """Status, die drueben in der Pipeline geaendert wurden, hierher."""
    filters = [["modified", ">", settings.deals_modified]] if settings.deals_modified else None
    rows = crm.list("CRM Deal", fields=("name", "status", "modified"), filters=filters, order_by="modified asc")
    changed = 0
    newest = settings.deals_modified
    refs = {ref.remote_name: ref for ref in RecordRef.objects.filter(kind="deal", remote_name__in=[r["name"] for r in rows])}
    for row in rows:
        newest = max(newest, str(row.get("modified") or ""))
        ref = refs.get(row["name"])
        status = BY_LABEL.get(str(row.get("status") or ""))
        if ref is None or status is None or status == ref.pushed_status:
            continue  # kein Deal von hier, ein fremder Status oder unser eigener
        if set_organization_status(ref.record_id, status):
            changed += 1
        RecordRef.objects.filter(pk=ref.pk).update(pushed_status=status)
    FrappeCrmSettings.objects.filter(pk=settings.pk).update(deals_modified=newest)
    settings.deals_modified = newest
    return changed


def run() -> str:
    """Status anlegen, Warteschlange, Geaendertes schicken, Status der Deals holen."""
    settings = FrappeCrmSettings.load()
    if not settings.ready:
        return "Nicht eingerichtet."
    now = timezone.now()
    try:
        crm = client(settings)
        statuses = ensure_statuses(crm)
        problems: dict = {}
        queued = flush(crm, problems)
        sent = push_changed(crm, settings, time.monotonic() + BUDGET_SECONDS, problems)
        pulled = pull_deals(crm, settings)
    except FrappeCrmError as error:
        FrappeCrmSettings.objects.filter(pk=settings.pk).update(last_error=str(error)[:300], last_sync_at=now)
        raise
    problems.pop("_seen", None)
    report = {**sent, "queued": queued, "statuses": statuses, "pulled": pulled, **problems}
    FrappeCrmSettings.objects.filter(pk=settings.pk).update(last_error="", last_sync_at=now, last_report=report)
    return (f"Organisationen {sent['organization']} · Kontakte {sent['contact']} · Deals {sent['deal']} · "
            f"Aktivitäten {sent['activity']} · "
            f"Status aus Frappe CRM {pulled}" + (f" · abgelehnt {problems['rejected']}" if problems.get("rejected") else ""))
