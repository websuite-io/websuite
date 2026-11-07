"""
Der Abgleich zwischen Frappe Helpdesk und den Tickets.

**Helpdesk → WebSuite** (`pull`): Tickets, deren Kunde einer Organisation zugeordnet ist, werden
Tickets dieser Organisation; die Kategorie ihres Status sagt den Status hier. Was Kunde und Team
einander schreiben (*Communication*), wird ein oeffentlicher Eintrag im Verlauf - der Kunde liest
ihn im Portal. Geholt wird nur, was seit dem letzten Abgleich geaendert wurde (`modified`).
Alles laeuft ueber `modules/tickets/public/`, mit `importing`: nichts davon geht zurueck.

**WebSuite → Helpdesk** (`enqueue`, `flush`): ein neues Ticket, eine Antwort an oder vom Kunden,
ein Statuswechsel kommen in die Warteschlange und gehen nach dem Speichern hinaus. Interne
Notizen bleiben hier.

**Je Unternehmen** (Core 1.3.5, Stufe 6): jedes Unternehmen hat seine eigene Konfiguration (Verbindung,
Kunden, Stand). Der Lauf geht alle bereiten der Reihe nach durch; scheitert eine, laufen die anderen
weiter, und jede merkt sich ihren eigenen Fehler.
"""

from __future__ import annotations

import logging
import re
from contextvars import ContextVar
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.backend.platform import connections
from modules.crm.public import organization_fits_company
from modules.tickets.public import (
    MAX_ATTACHMENT_BYTES,
    add_external_attachment,
    add_external_comment,
    attachment_for_export,
    known_attachments,
    set_attachment_external,
    event_for_export,
    external_tickets,
    set_event_external,
    set_ticket_external,
    ticket_external,
    upsert_external_ticket,
)

from .helpdesk import Helpdesk, HelpdeskError, to_text
from .models import SOURCE, CustomerMapping, HelpdeskSettings, Outbox
from core.backend.i18n import tr

log = logging.getLogger(__name__)

#: Kategorie des Status im Helpdesk → Status hier.
FROM_CATEGORY = {"Open": "open", "Paused": "waiting", "Resolved": "done"}
#: Status hier → Kategorie im Helpdesk; „in Arbeit“ kennt der Helpdesk nicht, das ist dort offen.
TO_CATEGORY = {"open": "Open", "in_progress": "Open", "waiting": "Paused", "done": "Resolved"}
#: Welcher Status einer Kategorie bevorzugt wird, wenn es mehrere gibt.
PREFERRED = {"Open": "Open", "Paused": "Replied", "Resolved": "Resolved"}
#: Der Zusatz, den ein Ticket aus der WebSuite im Helpdesk traegt - hier wird er wieder weggelassen.
ORIGIN = "\n\n— {number} aus der WebSuite"
#: Nummern seit 25.10.2026 mit dem, woran das Ticket hängt (`O3305PR1T2`), davor nur `T2`; seit Core
#: 1.3.5 (Stufe 6) auch mit dem Kurzzeichen des Unternehmens vorn (`OM-O3305PR1T2`, `OM-T3`).
ORIGIN_RE = re.compile(r"\s*— (?:[A-Z0-9]{2,6}-)?(?:O\w*)?T\d+ aus der WebSuite\s*$")

#: „Jetzt abgleichen“: der Lauf nimmt nur die Konfigurationen dieser Unternehmen. Die Aufgabe laeuft im
#: selben Thread (`schedules.run`), die Wahl reicht also hinein.
only_companies: ContextVar[set[str] | None] = ContextVar("tickets_helpdesk_only", default=None)


def client(settings: HelpdeskSettings) -> Helpdesk:
    connection = connections.get(settings.connection_id, "frappe")
    if connection is None:
        raise HelpdeskError(tr("Keine Verbindung zum Helpdesk gewählt."))
    return Helpdesk.for_connection(connection)


def _organization_model():
    return CustomerMapping._meta.get_field("organization").related_model


def suggest_organization(customer: str) -> str | None:
    """Zu einem Kunden im Helpdesk die Organisation mit demselben Namen."""
    found = _organization_model().objects.filter(name__iexact=customer.strip()).values_list("id", flat=True).first()
    return str(found) if found else None


def refresh_customers(helpdesk: Helpdesk, settings: HelpdeskSettings) -> dict[str, CustomerMapping]:
    """Die Kunden des Helpdesk nachtragen (je Konfiguration); Zuordnungen bleiben. Ein neuer Kunde mit
    dem Namen einer Organisation des Unternehmens wird ihr gleich zugeordnet."""
    names = helpdesk.customers()
    mine = CustomerMapping.objects.filter(settings=settings)
    for name in names:
        mapping, created = CustomerMapping.objects.update_or_create(settings=settings, customer=name,
                                                                    defaults={"present": True})
        if created:
            found = suggest_organization(name)
            if found and organization_fits_company(found, settings.company_pk()):
                CustomerMapping.objects.filter(pk=mapping.pk).update(organization_id=found)
    mine.exclude(customer__in=names).update(present=False)
    return {m.customer: m for m in mine}


def status_here(category: str, current: str | None) -> str:
    """Der Status hier - „in Arbeit“ bleibt, solange das Ticket im Helpdesk offen ist."""
    status = FROM_CATEGORY.get(category, "open")
    if status == "open" and current == "in_progress":
        return "in_progress"
    return status


def status_there(status: str, statuses: dict[str, str]) -> str | None:
    """Der Status im Helpdesk fuer einen Status hier - der uebliche Name seiner Kategorie."""
    category = TO_CATEGORY.get(status)
    if category is None:
        return None
    preferred = PREFERRED[category]
    if statuses.get(preferred) == category:
        return preferred
    return next((name for name, cat in statuses.items() if cat == category), None)


def _same(a: str, b: str) -> bool:
    return " ".join(a.split()) == " ".join(b.split())


def pull_communications(helpdesk: Helpdesk, ticket: str, ticket_id: str, description: str, raw: str = "",
                        zone: str = "") -> int:
    added = 0
    items = helpdesk.communications(ticket)
    for item in items:
        if item.get("communication_type") not in (None, "", "Communication"):
            continue  # automatische Nachrichten des Helpdesk
        body = to_text(str(item.get("content") or ""))
        if not body or _same(body, description) or (raw and _same(body, raw)):
            continue  # die Beschreibung, die der Helpdesk beim Anlegen als erste Nachricht ablegt
        received = item.get("sent_or_received") == "Received"
        if add_external_comment(
            ticket_id, SOURCE, str(item["name"]), body=body,
            author_name=str(item.get("sender_full_name") or item.get("sender") or ("Kunde" if received else "")),
            from_customer=received, created_at=_when(item.get("creation"), zone),
        ):
            added += 1
    # Erst die Nachrichten, dann ihre Dateien - die brauchen den Eintrag ihrer Nachricht.
    pull_files(helpdesk, ticket_id, items, description, raw)
    return added


def pull_files(helpdesk: Helpdesk, ticket_id: str, items: list[dict], description: str, raw: str) -> int:
    """Dateien an den Nachrichten - an den Eintrag dieser Nachricht; die der ersten (der Beschreibung) ans
    Anlegen. Geladen wird nur, was hier noch fehlt; was von hier kam, kennt seine Kennung."""
    first = {str(i["name"]) for i in items
             if _same(to_text(str(i.get("content") or "")), description)
             or (raw and _same(to_text(str(i.get("content") or "")), raw))}
    known = known_attachments(ticket_id)
    added = 0
    for found in helpdesk.files_of("Communication", [str(i["name"]) for i in items]):
        if str(found["name"]) in known or not found.get("file_url"):
            continue
        # Leer oder zu gross: nicht erst laden - hier nimmt sie ohnehin niemand (Ticket 1.0).
        size = found.get("file_size")
        if isinstance(size, int) and not 0 < size <= MAX_ATTACHMENT_BYTES:
            continue
        message = str(found.get("attached_to_name") or "")
        if add_external_attachment(
            ticket_id, SOURCE, str(found["name"]), name=str(found.get("file_name") or "datei"),
            content=helpdesk.download(str(found["file_url"]), limit=MAX_ATTACHMENT_BYTES),
            event_external_id="" if message in first else message,
        ):
            added += 1
    return added


def _when(value, zone: str = "") -> datetime | None:
    """`creation` von Frappe steht ohne Zone in der Zeit der Site (`zone`); ohne sie in der eigenen."""
    parsed = parse_datetime(str(value or ""))
    if parsed is None or not timezone.is_naive(parsed):
        return parsed
    try:
        return parsed.replace(tzinfo=ZoneInfo(zone)) if zone else timezone.make_aware(parsed)
    except ZoneInfoNotFoundError:
        return timezone.make_aware(parsed)


def known_tickets(settings: HelpdeskSettings) -> dict[str, dict]:
    """Die Tickets dieser Konfiguration nach Namen im Helpdesk - nur ihres Unternehmens, nur ihre Kennungen."""
    found = external_tickets(SOURCE, company_id=settings.company_pk(), prefix=settings.prefix)
    return {name: ticket for name, ticket in found.items() if ":" not in name}


def pull(helpdesk: Helpdesk, settings: HelpdeskSettings) -> dict:
    mappings = refresh_customers(helpdesk, settings)
    statuses = helpdesk.statuses()
    zone = helpdesk.time_zone()
    known = known_tickets(settings)
    # Je Unternehmen (Core 1.3.5): neue Tickets landen im Unternehmen der Konfiguration.
    company = settings.company_pk()
    report = {"tickets": 0, "created": 0, "updated": 0, "comments": 0, "skipped": 0}
    newest = settings.last_modified
    for row in helpdesk.tickets_since(settings.last_modified):
        newest = max(newest, str(row.get("modified") or ""))
        mapping = mappings.get(str(row.get("customer") or ""))
        if mapping is None or not mapping.organization_id:
            continue  # kein Kunde einer Organisation: bleibt im Helpdesk
        if not organization_fits_company(mapping.organization_id, company):
            continue  # eine Organisation eines anderen Unternehmens (getrennte Kartei): bleibt drueben
        name = str(row["name"])
        report["tickets"] += 1
        raw = to_text(str(row.get("description") or ""))
        description = ORIGIN_RE.sub("", raw)
        current = known.get(name, {}).get("status")
        result = upsert_external_ticket(
            SOURCE, settings.external_id(name), organization_id=str(mapping.organization_id),
            title=str(row.get("subject") or ""), description=description,
            status=status_here(statuses.get(str(row.get("status") or ""), ""), current), company_id=company,
        )
        if result.get("skipped"):
            report["skipped"] += 1  # das Ticket gehoert einem anderen Unternehmen - bleibt, wie es ist
            continue
        report["created"] += result["created"]
        report["updated"] += result["changed"] and not result["created"]
        report["comments"] += pull_communications(helpdesk, name, result["id"], description, raw, zone)
    HelpdeskSettings.objects.filter(pk=settings.pk).update(last_modified=newest)
    settings.last_modified = newest
    return report


# --- WebSuite → Helpdesk -----------------------------------------------------------


def enqueue(kind: str, ticket_id, event_id=None, *, settings: HelpdeskSettings) -> None:
    """In die Warteschlange der Konfiguration `settings` - der des Unternehmens des Tickets."""
    Outbox.objects.create(settings=settings, kind=kind, ticket_id=ticket_id, event_id=event_id)
    pk = settings.pk
    transaction.on_commit(lambda: _flush_quietly(pk))


def _flush_quietly(settings_pk) -> None:
    try:
        settings = HelpdeskSettings.objects.filter(pk=settings_pk).first()
        if settings is not None and settings.ready:
            flush(client(settings), settings)
    except HelpdeskError as error:
        log.warning("Helpdesk nicht erreicht, bleibt in der Warteschlange: %s", error)


def customer_for(helpdesk: Helpdesk, settings: HelpdeskSettings, organization_id: str, organization_name: str) -> str:
    """Der Kunde der Organisation im Helpdesk - gibt es keinen, wird er mit ihrem Namen angelegt."""
    mapping = CustomerMapping.objects.filter(settings=settings, organization_id=organization_id, present=True).first()
    if mapping:
        return mapping.customer
    name = helpdesk.ensure_customer(organization_name)
    CustomerMapping.objects.update_or_create(settings=settings, customer=name,
                                             defaults={"organization_id": organization_id, "present": True})
    return name


def flush(helpdesk: Helpdesk, settings: HelpdeskSettings) -> int:
    """Die Warteschlange abarbeiten - beim ersten Fehler aufhoeren, der Rest bleibt in Reihenfolge."""
    done = 0
    statuses: dict[str, str] | None = None
    for item in Outbox.objects.filter(settings=settings):
        try:
            if item.kind in (Outbox.STATUS, Outbox.CANCEL) and statuses is None:
                statuses = helpdesk.statuses()
            _send(helpdesk, settings, item, statuses or {})
        except HelpdeskError as error:
            Outbox.objects.filter(pk=item.pk).update(attempts=item.attempts + 1, last_error=str(error)[:300])
            raise
        item.delete()
        done += 1
    return done


def _send(helpdesk: Helpdesk, settings: HelpdeskSettings, item: Outbox, statuses: dict[str, str]) -> None:
    ticket = ticket_external(item.ticket_id)
    if ticket is None or not ticket["organization_id"]:
        return
    linked = ticket["external_source"] == SOURCE and ticket["external_id"]
    if item.kind == Outbox.CREATE_TICKET:
        if linked:
            return
        customer = customer_for(helpdesk, settings, ticket["organization_id"], ticket["organization_name"])
        if ticket["user_email"]:
            helpdesk.ensure_contact(ticket["user_email"], ticket["user_name"], customer)
        description = ticket["description"] + (ORIGIN.format(number=ticket["number"]) if ticket["number"] else "")
        created = helpdesk.create_ticket(subject=ticket["title"], description=description.strip(), customer=customer,
                                         raised_by=ticket["user_email"], raised_by_name=ticket["user_name"])
        set_ticket_external(item.ticket_id, SOURCE, settings.external_id(created["name"]))
        return
    if not linked:
        raise HelpdeskError(tr("Das Ticket im Helpdesk fehlt noch."))
    name = settings.remote_name(ticket["external_id"])
    if item.kind == Outbox.REPLY:
        event = event_for_export(item.event_id)
        if event is None or event["external_id"]:
            return
        posted = helpdesk.add_communication(
            name, ticket["title"], body=event["body"], received=event["from_customer"],
            sender=event["author_email"], sender_name=event["author"],
        )
        if posted:
            set_event_external(item.event_id, posted)
        return
    if item.kind == Outbox.ATTACH:
        data = attachment_for_export(item.event_id)
        if data is None or data["external_id"]:
            return  # weg oder schon drüben
        # An die Nachricht, zu der er gehört - sonst (beim Anlegen) an das Ticket selbst.
        doctype, docname = ("Communication", data["event_external_id"]) if data["event_external_id"] \
            else ("HD Ticket", name)
        if data["event_kind"] == "comment" and not data["event_external_id"]:
            raise HelpdeskError(tr("Die Nachricht zu diesem Anhang ist noch nicht im Helpdesk."))
        uploaded = helpdesk.upload_file(doctype, docname, data["name"], data["content"])
        if uploaded.get("name"):
            set_attachment_external(item.event_id, str(uploaded["name"]))
        return
    target = "Closed" if item.kind == Outbox.CANCEL and statuses.get("Closed") else status_there(
        "done" if item.kind == Outbox.CANCEL else ticket["status"], statuses)
    if target:
        helpdesk.set_status(name, target)


# --- Der Lauf ---------------------------------------------------------------------


def run_one(settings: HelpdeskSettings) -> dict:
    """Eine Konfiguration: erst ihre Warteschlange, dann holen. Ihr Stand steht danach an ihr."""
    now = timezone.now()
    try:
        helpdesk = client(settings)
        sent = flush(helpdesk, settings)
        report = {**pull(helpdesk, settings), "sent": sent}
    except HelpdeskError as error:
        HelpdeskSettings.objects.filter(pk=settings.pk).update(last_error=str(error)[:300], last_sync_at=now)
        raise
    except Exception as error:
        # Ein Fehler hier (nicht im Helpdesk): ins Log, an der Konfiguration nur ein Satz ohne Interna.
        log.exception("Abgleich mit dem Helpdesk (Konfiguration %s) gescheitert", settings.pk)
        message = tr("Der Abgleich ist gescheitert.")
        HelpdeskSettings.objects.filter(pk=settings.pk).update(last_error=message, last_sync_at=now)
        raise HelpdeskError(message) from error
    HelpdeskSettings.objects.filter(pk=settings.pk).update(last_error="", last_sync_at=now, last_report=report)
    return report


def run() -> str:
    """
    Alle bereiten Konfigurationen nacheinander - als Aufgabe des Core und von „Jetzt abgleichen“
    (dort nur die sichtbaren oder die eines Unternehmens, `only_companies`). Scheitert eine, laufen
    die anderen weiter; der Lauf meldet die Fehler danach gesammelt.
    """
    wanted = only_companies.get()
    configs = [s for s in HelpdeskSettings.ready_ones() if wanted is None or s.company_pk() in wanted]
    if not configs:
        return "Nicht eingerichtet."
    total = {"tickets": 0, "created": 0, "updated": 0, "comments": 0, "sent": 0}
    errors = []
    for settings in configs:
        try:
            report = run_one(settings)
        except HelpdeskError as error:
            errors.append(str(error))
            continue
        for key in total:
            total[key] += report.get(key, 0)
    if errors:
        raise HelpdeskError(" · ".join(errors)[:500])
    return (f"{total['tickets']} Tickets · neu {total['created']} · geändert {total['updated']} · "
            f"Antworten {total['comments']} · gesendet {total['sent']}")


def last_sync_age(settings: HelpdeskSettings, now: datetime | None = None) -> float | None:
    if settings.last_sync_at is None:
        return None
    return ((now or timezone.now()) - settings.last_sync_at).total_seconds()
