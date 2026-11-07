"""
Import aus NocoDB: eine Tabelle, in der jede Zeile eine Person bei einer Firma ist.

So ist die NocoDB von BIT-TAG gebaut (Tabelle „Organisationen", Stand 18.10.2026):
`Name` ist die Person, `Organisation` der Firmenname als Text, dazu Position,
Telefon, LinkedIn und der Status im Vertrieb. Daraus werden hier drei Zeilen
des CRM:

- **Organisation** - eine je Firmenname; mehrere Personen derselben Firma teilen
  sie. Ohne Firmennamen steht der Name der Person dafuer. Sie traegt die Zeilen
  ihrer Personen (`external_data.rows`, nur lesen) und den **Status** im Vertrieb:
  der am weitesten gekommene ihrer Zeilen, nach der Regel des CRM
  (`public.combine_people`), dazu Herkunft und Ansprechpartner.
- **Kontakt** - die Person, `Name` geteilt in Vor- und Nachname; die Notizen der
  Zeile stehen an ihm.

Seit CRM 0.9 ohne Lead: vorher war jede Zeile auch ein Lead mit Status und Notizen.

**Ein zweiter Lauf legt nichts doppelt an.** Der Kontakt traegt die Id der
NocoDB-Zeile in `external_id`, die Organisation ihren Namen; welche Zeile an
welcher Organisation steht, sagen ihre `rows`. Geaendert wird nur, was sich in
NocoDB seit dem letzten Lauf geaendert hat (die Zeile weicht von der gespeicherten
ab) - und auch das nicht, wenn es im CRM ebenfalls geaendert wurde: das ist ein
**Konflikt**, er bleibt stehen und steht im Bericht. Fuer den Status heisst das:
er kommt nur, wenn er im CRM noch der ist, den die Zeilen beim letzten Lauf
ergaben. Ein Anruf, der hier den Status setzt, wird also nie still von einer
aelteren NocoDB-Zeile ueberschrieben.

Die uebrigen Tabellen der Base (Sales, Projekte, Abos, Tickets …) kommen als
Spiegel mit (`import_linked`): alle Felder, nur lesen, an die Organisationen
(und ihre Personen) gehaengt.

Die Richtung ist nur NocoDB -> CRM. Zugang ueber die Umgebung, nie im Code:

- ``MODULSTACK_NOCODB_URL`` - z. B. ``https://data.example.org``
- ``MODULSTACK_NOCODB_TOKEN`` - ein API-Token, Lesen genuegt
- ``MODULSTACK_CRM_NOCODB_TABLE`` - die Id der Tabelle (``m…``)
- ``MODULSTACK_CRM_NOCODB_VIEW`` - optional, nur die Zeilen dieser Ansicht
"""

import logging
import os
import re
from dataclasses import dataclass, field

from django.db import IntegrityError, transaction
from django.utils.dateparse import parse_datetime

from core.backend.outbound import OutboundError, request

from core.backend.database.companies import first_company
from modules.crm.public import (
    ORGANIZATION_STATUSES, Contact, Organization, combine_people, customer_file_shared, external_rows, importing,
    organization_number_free, organization_state, split_phone, write_organization_state,
)

from . import nocodb_config
from .models import ExternalLink, ExternalRecord, ExternalTable
from core.backend.i18n import tr

logger = logging.getLogger(__name__)

PAGE = 100

#: `Status - Vertrieb` in NocoDB -> der Status im CRM. Fehlt ein Wert, gilt „lead".
STATUS = {
    "Lead": "lead",
    "Quali-Call": "quali_call",
    "Quali-Call-FollowUP": "quali_call_followup",
    "Mehrwert-Call": "mehrwert_call",
    "Mehrwert-Call-FollowUp": "mehrwert_call_followup",
    "Closing-Call": "closing_call",
    "Closing-Call-FollowUP": "closing_call_followup",
    "Kunde": "kunde",
    "Unqualifiziert": "unqualifiziert",
    "Gekündigt": "gekuendigt",
    "Doppelt": "doppelt",
    "Defekt": "defekt",
    "Zulieferer/Geschäftspartner": "partner",
}



class NocoDBError(Exception):
    """Etwas, das man dem Menschen am Befehl zeigen kann."""


@dataclass
class Report:
    rows: int = 0
    created: dict = field(default_factory=lambda: {"organizations": 0, "contacts": 0, "rows": 0})
    updated: int = 0
    unchanged: int = 0
    conflicts: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    #: Nummern, die sich nicht in Teile zerlegen liessen - die Zeile kommt trotzdem.
    phones_skipped: int = 0
    #: Status aus NocoDB ohne Zuordnung -> wie oft; sie zaehlen als „Lead".
    status_unmapped: dict = field(default_factory=dict)
    #: Weitere Tabellen: Name -> (Zeilen, davon mit einer Organisation verknuepft).
    linked: dict = field(default_factory=dict)
    #: Neue Organisationen, deren KontaktID schon eine andere als Nummer hat - sie kamen hinten an:
    #: `[{"name", "wanted", "got"}]` (`O{wanted}` gewollt, `got` bekommen).
    numbers_taken: list = field(default_factory=list)


#: Die Spalte, deren Zahl die Nummer der Organisation wird (`O{KontaktID}`) - die kleinste ihrer
#: Zeilen. Entschieden am 25.10.2026 (`docs/module/crm/roadmap/v0-7/nummern.md`).
NUMBER_COLUMN = "KontaktID"


def contact_number(row: dict) -> int | None:
    """Die KontaktID einer Zeile als Zahl - `None`, wenn keine oder keine gueltige."""
    value = (row or {}).get(NUMBER_COLUMN)
    if isinstance(value, bool):
        return None
    try:
        number = int(str(value).strip()) if value not in (None, "") else None
    except ValueError:
        return None
    return number if number and 0 < number <= 2_147_483_647 else None


def contact_numbers() -> dict[str, int]:
    """Je Organisation die kleinste KontaktID ihrer NocoDB-Zeilen (`Organization.external_data`, seit CRM 0.7)."""
    numbers: dict[str, int] = {}
    for organization_id, data in Organization.objects.exclude(external_data={}).values_list("pk", "external_data"):
        found = [n for n in (contact_number(row) for row in external_rows(data)) if n is not None]
        if found:
            numbers[str(organization_id)] = min(found)
    return numbers


def config() -> dict:
    """
    Zugang und Tabelle - aus den Einstellungen (Verbindung im Core, `nocodb_config`),
    sonst aus der Umgebung. Die Umgebung bleibt Rueckfall fuer einen Betrieb, der
    noch nichts eingestellt hat.
    """
    from core.backend.platform import connections

    stored = nocodb_config.read()
    connection = connections.get(stored.get("connection_id"), "nocodb")
    if connection is not None:
        values = {
            "url": connection.url.rstrip("/"),
            "token": connection.secret,
            "table": stored.get("people_table") or "",
            "base": stored.get("base_id") or "",
            "view": "",
        }
        if not values["table"]:
            raise NocoDBError(tr("In den CRM-Einstellungen ist keine Personentabelle gewählt."))
        if not values["token"]:
            raise NocoDBError(tr("Die NocoDB-Verbindung hat keinen Token."))
        return values

    values = {
        "url": os.environ.get("MODULSTACK_NOCODB_URL", "").rstrip("/"),
        "token": os.environ.get("MODULSTACK_NOCODB_TOKEN", ""),
        "table": os.environ.get("MODULSTACK_CRM_NOCODB_TABLE", ""),
        "base": "",
        "view": os.environ.get("MODULSTACK_CRM_NOCODB_VIEW", ""),
    }
    missing = [name for name in ("url", "token", "table") if not values[name]]
    if missing:
        raise NocoDBError(
            "NocoDB ist nicht eingerichtet: in den CRM-Einstellungen eine Verbindung wählen "
            "(oder in der Umgebung: "
            + ", ".join({"url": "MODULSTACK_NOCODB_URL", "token": "MODULSTACK_NOCODB_TOKEN",
                         "table": "MODULSTACK_CRM_NOCODB_TABLE"}[m] for m in missing)
            + ")."
        )
    if values["url"].startswith("http://"):
        # Der Token steht im Header - nie unverschluesselt.
        raise NocoDBError(tr("MODULSTACK_NOCODB_URL muss mit https:// beginnen."))
    return values


def config_for_discovery() -> dict:
    """Wie `config()`, aber ohne Personentabelle - die waehlt man erst nach dem Holen der Tabellen."""
    from core.backend.platform import connections

    stored = nocodb_config.read()
    connection = connections.get(stored.get("connection_id"), "nocodb")
    if connection is None:
        raise NocoDBError(tr("Erst eine NocoDB-Verbindung wählen."))
    if not stored.get("base_id"):
        raise NocoDBError(tr("Erst eine Base wählen."))
    return {"url": connection.url.rstrip("/"), "token": connection.secret, "base": stored["base_id"], "table": ""}


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `nocodb` (Einstellungen → Verbindungen): liefert die Basen."""
    cfg = {"url": connection.url.rstrip("/"), "token": connection.secret}
    if not cfg["token"]:
        return {"ok": False, "detail": "Kein Token hinterlegt."}
    try:
        data = _get(cfg, "/api/v2/meta/bases/")
    except NocoDBError as error:
        return {"ok": False, "detail": str(error)}
    bases = [{"id": b.get("id"), "title": b.get("title")} for b in data.get("list") or [] if b.get("id")]
    return {"ok": True, "detail": f"{len(bases)} Basen", "extra": {"bases": bases}}


def connection_in_use(connection) -> list[str]:
    """Wer die Verbindung nutzt - fuer die Rueckfrage beim Loeschen."""
    return ["crm.connection.usedBy"] if nocodb_config.read().get("connection_id") == str(connection.id) else []


def discover(cfg: dict) -> list[dict]:
    """
    Alle Tabellen der Base mit Spalten und Zeilenzahl - fuer „Tabellen aktualisieren".
    Die Base kommt aus den Einstellungen, sonst aus der Personentabelle.
    """
    base = cfg.get("base")
    if not base:
        if not cfg.get("table"):
            raise NocoDBError(tr("Erst eine Base wählen."))
        base = _get(cfg, f"/api/v2/meta/tables/{cfg['table']}")["base_id"]
    found = []
    for table in _get(cfg, f"/api/v2/meta/bases/{base}/tables").get("list") or []:
        meta = _get(cfg, f"/api/v2/meta/tables/{table['id']}")
        columns = [column_info(c) for c in meta.get("columns") or [] if not c.get("system") and not c["title"].startswith("nc_")]
        rows = (_get(cfg, f"/api/v2/tables/{table['id']}/records", {"limit": 1}).get("pageInfo") or {}).get("totalRows")
        found.append({"id": table["id"], "title": table["title"], "columns": columns, "rows": rows or 0})
    return found


def _get(cfg: dict, path: str, params: dict | None = None) -> dict:
    try:
        response = request(
            "GET", f"{cfg['url']}{path}", purpose="crm.nocodb", headers={"xc-token": cfg["token"]}, params=params,
        )
    except OutboundError as error:
        raise NocoDBError(tr("NocoDB antwortet nicht wie erwartet: {error}", error=error)) from error
    return response.json()


def fetch_table(cfg: dict, table: str, view: str = "") -> list[dict]:
    """Alle Zeilen einer Tabelle, seitenweise."""
    rows, offset = [], 0
    while True:
        params = {"limit": PAGE, "offset": offset}
        if view:
            params["viewId"] = view
        data = _get(cfg, f"/api/v2/tables/{table}/records", params)
        page = data.get("list") or []
        rows += page
        offset += len(page)
        if not page or (data.get("pageInfo") or {}).get("isLastPage"):
            return rows


def fetch(cfg: dict) -> list[dict]:
    """Alle Zeilen der Haupttabelle (Personen bei Firmen)."""
    return fetch_table(cfg, cfg["table"], cfg["view"])


# --- Zerlegen ---------------------------------------------------------------


def text(value) -> str:
    return "" if value is None else str(value).strip()


def split_name(name: str) -> tuple[str, str]:
    """`Anna Maria Schmidt` -> (`Anna`, `Maria Schmidt`): das erste Wort ist der Vorname."""
    parts = name.split()
    if len(parts) < 2:
        return "", name.strip()
    return parts[0], " ".join(parts[1:])


def postal_code(value) -> str:
    """NocoDB fuehrt die PLZ als Zahl: aus `1234` wird wieder `01234`."""
    code = text(value)
    if code.endswith(".0"):
        code = code[:-2]
    return code.zfill(5) if code.isdigit() and len(code) == 4 else code


def display(value) -> str:
    """Eine Verknuepfung, wie NocoDB sie liefert (`{"Id": 3, "Name": "…"}`), als Text."""
    if isinstance(value, list):
        return ", ".join(filter(None, (display(v) for v in value)))
    if isinstance(value, dict):
        shown = [v for k, v in value.items() if k != "Id" and v not in (None, "")]
        return text(shown[0]) if shown else text(value.get("Id"))
    return text(value)


def clean(row: dict, skip=()) -> dict:
    """
    Eine Zeile zum Aufbewahren und Anzeigen: alle gefuellten Felder, Verknuepfungen
    als Text. Ohne die Hilfsspalten von NocoDB (`nc_…`) und ohne Zaehler (`Sales: 2`).
    """
    out = {}
    for key, value in row.items():
        if key.startswith("nc_") or key in skip or value in (None, "", [], {}):
            continue
        if isinstance(value, (dict, list)):
            value = display(value)
            if not value:
                continue
        out[key] = value
    return out


def org_key(name: str) -> str:
    return "nocodb-org:" + " ".join(name.casefold().split())


#: Welche Spalte der Personentabelle welches Feld im CRM fuellt - die Vorgabe ist
#: die Tabelle „Organisationen" von BIT-TAG. In den Einstellungen aenderbar
#: (`mapping.fields`); ein leerer Wert heisst „nicht uebernehmen". Die Schluessel `lead.*` heissen
#: weiter so (sie stehen in gespeicherten Einstellungen): Status und Herkunft gehen seit CRM 0.9 an die
#: Organisation, die Notizen an den Kontakt.
DEFAULT_FIELDS = {
    "organization.name": "Organisation",
    "organization.industry": "Branche",
    "organization.city": "Ort",
    "organization.website": "Webseite",
    "organization.email": "E-Mail (Allgemein)",
    "organization.street": "Straße & Hausnummer",
    "organization.postal_code": "PLZ",
    "contact.full_name": "Name",
    "contact.first_name": "",
    "contact.last_name": "",
    "contact.role": "Position",
    "contact.email": "E-Mail (Persönlich)",
    "contact.phone": "Nummer",
    "contact.linkedin_url": "LinkedIn URL",
    "lead.status": "Status - Vertrieb",
    "lead.source": "Herkunft",
    "lead.notes": "Notizen",
}


def effective_mapping(stored: dict | None = None) -> dict:
    """Die Zuordnung, wie sie gilt: Vorgabe, darueber die Einstellungen."""
    stored = stored or {}
    fields = {**DEFAULT_FIELDS, **{k: v for k, v in (stored.get("fields") or {}).items() if k in DEFAULT_FIELDS}}
    status = {**STATUS, **{k: v for k, v in (stored.get("status") or {}).items() if v in dict(ORGANIZATION_STATUSES)}}
    return {"fields": fields, "status": status}


def parse(row: dict, mapping: dict | None = None) -> dict:
    """Eine NocoDB-Zeile -> die Felder von Organisation, Kontakt und Stand (`lead`: Status, Herkunft, Notizen)."""
    mapping = mapping or effective_mapping()
    fields = mapping["fields"]

    def col(name: str) -> str:
        column = fields.get(name) or ""
        return text(row.get(column)) if column else ""

    first, last = col("contact.first_name"), col("contact.last_name")
    person = " ".join(part for part in (first, last) if part) or col("contact.full_name")
    if not (first or last):
        first, last = split_name(person) if person else ("", "")
    company = col("organization.name")
    org = {
        "name": company or person,
        "industry": col("organization.industry"),
        "city": col("organization.city"),
        "website": col("organization.website"),
        "email": col("organization.email"),
        "street": col("organization.street"),
        "postal_code": postal_code(row.get(fields.get("organization.postal_code") or "")) if fields.get("organization.postal_code") else "",
    }
    contact = None
    if person and person != company:
        contact = {
            "first_name": first,
            "last_name": last,
            "role": col("contact.role"),
            "email": col("contact.email"),
            "linkedin_url": col("contact.linkedin_url"),
        }
    phone_raw = col("contact.phone")
    status_raw = col("lead.status")
    lead = {
        "status": mapping["status"].get(status_raw, "lead"),
        "source": col("lead.source"),
        "notes": col("lead.notes"),
    }
    unmapped = bool(status_raw) and status_raw not in mapping["status"]
    return {"org": org, "contact": contact, "phone": split_phone(phone_raw), "phone_raw": phone_raw, "lead": lead,
            "status_unmapped": status_raw if unmapped else ""}


# --- Uebernehmen ------------------------------------------------------------


def _changed_here(obj) -> bool:
    """Seit dem letzten Lauf im CRM geaendert?"""
    return obj.synced_at is not None and obj.updated_at > obj.synced_at


def _mark_synced(obj):
    # `updated_at` ist auto_now; gleichgezogen heisst: seitdem nicht geaendert.
    type(obj).objects.filter(pk=obj.pk).update(synced_at=obj.updated_at)
    obj.synced_at = obj.updated_at


def _apply(obj, values: dict) -> bool:
    changed = False
    for name, value in values.items():
        if getattr(obj, name) != value:
            setattr(obj, name, value)
            changed = True
    return changed


def _organization(values: dict, user, report: Report, number: int | None = None, company=None) -> Organization:
    key = org_key(values["name"])
    # Je Unternehmen (CRM 0.8): bei getrennter Kartei nur die Organisationen des Unternehmens, in das
    # uebernommen wird; gemeinsam gibt es jede einmal.
    found = Organization.objects.filter(external_id=key)
    if company is not None and not customer_file_shared():
        found = found.filter(company_id=company)
    org = found.first()
    if org is None:
        # Die Nummer ist die KontaktID (`O{KontaktID}`); ist sie schon vergeben, zaehlt die
        # Organisation hinten weiter, und der Bericht sagt es.
        free = number is not None and organization_number_free(number)
        org = Organization(user=user, external_id=key, number=number if free else None, company_id=company, **values)
        org.save()
        _mark_synced(org)
        org._nocodb_new = True
        report.created["organizations"] += 1
        if number is not None and not free:
            report.numbers_taken.append({"name": org.name, "wanted": f"O{number}", "got": org.display_id})
        return org
    # Mehrere Personen derselben Firma: was fehlt, fuellt die naechste Zeile auf;
    # was dasteht, bleibt - die Organisation gehoert keiner einzelnen Zeile.
    filled = {name: value for name, value in values.items() if value and not getattr(org, name)}
    if filled and not _changed_here(org) and _apply(org, filled):
        org.save()
        _mark_synced(org)
    return org


def _in_trash(name: str, previous, company) -> bool:
    """Liegt die Organisation der Zeile (oder die, an der sie zuletzt stand) im Papierkorb? Dann bleibt sie dort."""
    if previous is not None and Organization.all_objects.filter(pk=previous, deleted_at__isnull=False).exists():
        return True
    key = org_key(name)
    found = Organization.objects.filter(external_id=key)
    trashed = Organization.all_objects.filter(external_id=key, deleted_at__isnull=False)
    if company is not None and not customer_file_shared():
        found, trashed = found.filter(company_id=company), trashed.filter(company_id=company)
    return not found.exists() and trashed.exists()


def _row_id(row: dict) -> str:
    return text((row or {}).get("Id"))


class Rows:
    """
    Welche NocoDB-Zeile an welcher Organisation steht (`external_data.rows`) - einmal gelesen, im Lauf
    nachgefuehrt. `before` merkt sich die Zeilen einer Organisation, wie sie vor dem Lauf standen: daraus
    weiss `settle`, was NocoDB beim letzten Mal sagte.
    """

    def __init__(self, company=None):
        self.home: dict[str, str] = {}
        self.rows: dict[str, list[dict]] = {}
        self.before: dict[str, list[dict]] = {}
        #: Organisationen, die dieser Lauf angelegt hat - ihr erster Stand kommt ohne Eintrag in der Chronik.
        self.fresh: set[str] = set()
        query = Organization.all_objects.exclude(external_data={})
        if company is not None and not customer_file_shared():
            query = query.filter(company_id=company)
        for pk, data in query.values_list("pk", "external_data"):
            rows = external_rows(data)
            if rows:
                self.rows[str(pk)] = rows
                for row in rows:
                    if _row_id(row):
                        self.home.setdefault(_row_id(row), str(pk))

    def stored(self, row_id: str) -> dict | None:
        org = self.home.get(row_id)
        return next((row for row in self.rows.get(org, ()) if _row_id(row) == row_id), None) if org else None

    def _touch(self, org: str) -> list[dict]:
        if org not in self.before:
            self.before[org] = list(self.rows.get(org, ()))
        return self.rows.setdefault(org, [])

    def put(self, row_id: str, org: str, row: dict) -> None:
        """Die Zeile an diese Organisation - und von der, an der sie bisher stand, weg."""
        old = self.home.get(row_id)
        if old and old != org:
            self._touch(old)
            self.rows[old] = [r for r in self.rows[old] if _row_id(r) != row_id]
        rows = self._touch(org)
        for index, existing in enumerate(rows):
            if _row_id(existing) == row_id:
                rows[index] = row
                break
        else:
            rows.append(row)
        self.home[row_id] = org

    def save(self) -> None:
        """Was sich geaendert hat, mit `update()` - ohne Signale und Chronik: die Zeilen gehoeren NocoDB."""
        for org in self.before:
            rows = self.rows.get(org) or []
            Organization.all_objects.filter(pk=org).update(external_data={"rows": rows} if rows else {})


def _row(row: dict, user, report: Report, rows: Rows, skip=(), mapping=None, numbers=None, company=None):
    row_id = _row_id(row)
    if not row_id:
        report.errors.append("Zeile ohne Id übersprungen.")
        return
    data = parse(row, mapping)
    if data["status_unmapped"]:
        report.status_unmapped[data["status_unmapped"]] = report.status_unmapped.get(data["status_unmapped"], 0) + 1
    if not data["org"]["name"]:
        report.errors.append(f"Zeile {row_id}: weder Name noch Organisation.")
        return
    if data["phone_raw"] and data["phone"] is None:
        report.phones_skipped += 1
    external = clean(row, skip)

    contacts = Contact.all_objects.select_related("organization").filter(external_id=row_id)
    if company is not None and not customer_file_shared():
        contacts = contacts.filter(company_id=company)
    contact = contacts.first()
    previous = rows.home.get(row_id) or (str(contact.organization_id) if contact else None)
    stored = rows.stored(row_id)
    if stored is not None and stored == external:
        report.unchanged += 1
        return

    if _in_trash(data["org"]["name"], previous, company) or (contact is not None and contact.in_trash):
        # Papierkorb (Core 1.3.8): was hier geloescht wurde, holt der Abgleich nicht neu herein.
        report.conflicts.append(f"Zeile {row_id} ({data['org']['name']}): liegt im Papierkorb.")
        return

    org = _organization(data["org"], user, report, (numbers or {}).get(org_key(data["org"]["name"])), company)
    if getattr(org, "_nocodb_new", False):
        rows.fresh.add(str(org.pk))
    if data["contact"] is not None:
        # Hat die Person in NocoDB die Firma gewechselt, geht der Kontakt mit. Die Notizen der Zeile
        # stehen an ihr (CRM 0.9, vorher am Lead).
        values = {**data["contact"], **(data["phone"] or {}), "organization": org}
        if data["lead"]["notes"]:
            values["notes"] = data["lead"]["notes"]
        if contact is None:
            contact = Contact(user=user, external_id=row_id, **values)
            contact.save()
            report.created["contacts"] += 1
            _mark_synced(contact)
        elif _changed_here(contact):
            report.conflicts.append(f"Zeile {row_id} ({data['org']['name']}): Person in NocoDB und im CRM geändert.")
        elif _apply(contact, values):
            contact.save()
            _mark_synced(contact)
    # Der Spiegel der NocoDB-Zeile gehoert NocoDB - er kommt immer, auch bei einem Konflikt.
    rows.put(row_id, str(org.pk), external)
    if stored is None:
        report.created["rows"] += 1
    else:
        report.updated += 1


def people(rows: list[dict], mapping: dict, organization_id) -> list[dict]:
    """Die Zeilen einer Organisation fuer die Regel des CRM (`combine_people`): Status, Herkunft, Person."""
    contacts = dict(Contact.objects.filter(organization_id=organization_id).exclude(external_id="")
                    .values_list("external_id", "pk"))
    out = []
    for row in rows:
        parsed = parse(row, mapping)
        out.append({"status": parsed["lead"]["status"], "source": parsed["lead"]["source"],
                    "contact_id": contacts.get(_row_id(row)), "assigned_to_id": None, "last_contacted_at": None,
                    "updated_at": parse_datetime(text(row.get("UpdatedAt")) or text(row.get("CreatedAt")) or "")})
    return out


LABELS = {"status": "Status", "source": "Herkunft"}


def settle(organization_id: str, before: list[dict], rows: list[dict], mapping: dict, report: Report,
           company=None, fresh: bool = False) -> dict:
    """
    Den Stand einer Organisation aus ihren Zeilen - ueber den Weg der Oberflaeche
    (`public.write_organization_state`: Chronik, Pruefung; im Import ohne Signal und Webhook).

    Je Feld (Status, Herkunft) gilt der Abgleich in drei Teilen: was die Zeilen **jetzt** ergeben, was sie
    **vor dem Lauf** ergaben, und was **im CRM** steht. Hat NocoDB nichts geaendert, bleibt das CRM; steht im
    CRM noch der alte Wert (oder keiner), kommt der neue; hat auch das CRM geaendert, ist es ein Konflikt.
    Der Ansprechpartner kommt nur, wenn die Organisation keinen hat.

    `fresh`: der Lauf hat die Organisation eben angelegt - ihr erster Stand ist kein Wechsel und kommt
    ohne Eintrag in der Chronik (wie „angelegt“ im Import).
    """
    if not rows:
        return {}
    new = combine_people(people(rows, mapping, organization_id), ) or {}
    old = combine_people(people(before, mapping, organization_id)) if before else None
    state = organization_state(organization_id, company) or {}
    values = {}
    for name in ("status", "source"):
        remote, earlier, here = new.get(name) or "", (old or {}).get(name), state.get(name) or ""
        if old is not None and remote == earlier:
            continue  # in NocoDB unveraendert - das CRM behaelt seinen Wert
        if not remote and name == "source":
            continue
        if old is None or not here or here == earlier:
            if remote != here:
                values[name] = remote
        elif here != remote:
            org = Organization.objects.filter(pk=organization_id).values_list("name", flat=True).first() or ""
            report.conflicts.append(f"{org}: {LABELS[name]} in NocoDB und im CRM geändert.")
    if new.get("contact_id") and not state.get("contact_id"):
        values["contact_id"] = new["contact_id"]
    if not values:
        return {}
    if fresh:
        Organization.objects.filter(pk=organization_id).update(**values)
        return {name: [state.get(name), value] for name, value in values.items()}
    return write_organization_state(organization_id, values, company=company)


def link_fields(cfg: dict) -> set[str]:
    """Die Verknuepfungen der Haupttabelle - in der Zeile stehen sie nur als Zaehler."""
    meta = _get(cfg, f"/api/v2/meta/tables/{cfg['table']}")
    return {c["title"] for c in meta.get("columns") or [] if c.get("uidt") in ("LinkToAnotherRecord", "Links")}


def import_rows(rows: list[dict], user=None, skip=(), mapping=None, company=None) -> Report:
    """
    `skip`: Felder, die nicht in den Spiegel der Zeile kommen (`link_fields`).
    `mapping`: die Zuordnung (`effective_mapping`); ohne gilt die Vorgabe.
    `company`: das Unternehmen, in das uebernommen wird (CRM 0.8) - ohne das erste.
    """
    mapping = mapping or effective_mapping()
    company = str(company or first_company().pk)
    report = Report(rows=len(rows))
    # Eine neue Organisation bekommt die kleinste KontaktID ihrer Zeilen - nicht die der ersten.
    numbers: dict[str, int] = {}
    for row in rows:
        number = contact_number(row)
        name = parse(row, mapping)["org"]["name"] if number is not None else ""
        if name and (org_key(name) not in numbers or number < numbers[org_key(name)]):
            numbers[org_key(name)] = number
    stored = Rows(company)
    with importing():
        for row in rows:
            try:
                with transaction.atomic():
                    _row(row, user, report, stored, skip, mapping, numbers, company)
            except IntegrityError as error:
                report.errors.append(f"Zeile {text(row.get('Id'))}: {error}")
        stored.save()
        # Erst wenn alle Zeilen stehen: der Stand jeder Organisation, deren Zeilen sich geaendert haben.
        for organization_id, before in stored.before.items():
            try:
                with transaction.atomic():
                    settle(organization_id, before, stored.rows.get(organization_id) or [], mapping, report, company,
                           fresh=organization_id in stored.fresh)
            except IntegrityError as error:
                report.errors.append(f"Organisation {organization_id}: {error}")
    return report


def column_info(column: dict) -> dict:
    """Eine Spalte so, wie die Liste sie braucht: Name, Typ von NocoDB, Optionen einer Auswahl."""
    options = [o.get("title") for o in (column.get("colOptions") or {}).get("options") or [] if o.get("title")]
    info = {"title": column["title"], "type": column.get("uidt") or ""}
    if options:
        info["options"] = options
    return info


def import_linked(cfg: dict, report: Report, user=None):
    """
    Die uebrigen Tabellen der Base spiegeln und an die Organisationen haengen - mit der Person, ueber
    deren Zeile sie verknuepft sind.

    Verknuepft wird ueber die Felder, die auf die Haupttabelle zeigen (Sales ->
    Kontakt). Eine Stufe weiter geht es nur ueber „gehoert zu" (`mo`): ein Ticket
    gehoert zu einem Projekt, das zu einer Person gehoert. Ueber viele-zu-viele
    nicht - sonst stuende jedes Produkt bei jedem Kunden, der es einmal kaufte.
    """
    main = _get(cfg, f"/api/v2/meta/tables/{cfg['table']}")
    tables = _get(cfg, f"/api/v2/meta/bases/{main['base_id']}/tables").get("list") or []
    titles = {t["id"]: t["title"] for t in tables}
    # Je Zeile der Personentabelle: ihre Organisation (`rows`) und ihr Kontakt.
    homes = Rows()
    person = dict(Contact.objects.exclude(external_id="").values_list("external_id", "id"))

    records = {}   # (Tabelle, Id) -> ExternalRecord
    direct = {}    # (Tabelle, Id) -> {Zeile der Personentabelle}
    parents = {}   # (Tabelle, Id) -> [(Tabelle, Id)] ueber „gehoert zu"
    for position, table in enumerate(tables):
        if table["id"] == cfg["table"] or not nocodb_config.table_settings(table["id"])["enabled"]:
            continue
        wanted_table = nocodb_config.table_settings(table["id"])
        meta = _get(cfg, f"/api/v2/meta/tables/{table['id']}")
        columns = [c for c in meta.get("columns") or [] if not c.get("system")]
        visible = [column_info(c) for c in columns if not c["title"].startswith("nc_")]
        shown = next((c["title"] for c in columns if c.get("pv")), "")
        links = [
            (c["title"], (c.get("colOptions") or {}).get("fk_related_model_id"), (c.get("colOptions") or {}).get("type"))
            for c in columns if c.get("uidt") == "LinkToAnotherRecord"
        ]
        rows = fetch_table(cfg, table["id"])
        seen = []
        for row in rows:
            row_id = text(row.get("Id"))
            if not row_id:
                continue
            key = (table["title"], row_id)
            seen.append(row_id)
            title = display(row.get(shown)) if shown else ""
            record, _ = ExternalRecord.objects.update_or_create(
                table=table["title"], external_id=row_id,
                defaults={"title": title[:300] or f"#{row_id}", "data": clean(row), "user": user},
            )
            records[key] = record
            for field_title, related, kind in links:
                value = row.get(field_title)
                items = value if isinstance(value, list) else [value] if isinstance(value, dict) else []
                ids = [text(item.get("Id")) for item in items if isinstance(item, dict) and item.get("Id") is not None]
                if related == cfg["table"]:
                    direct.setdefault(key, set()).update(i for i in ids if i in homes.home)
                elif kind == "mo" and related in titles:
                    parents.setdefault(key, []).extend((titles[related], i) for i in ids)
        ExternalRecord.objects.filter(table=table["title"]).exclude(external_id__in=seen).delete()
        ExternalTable.objects.update_or_create(
            name=table["title"],
            defaults={
                "external_id": table["id"], "columns": visible, "rows": len(seen), "position": position, "user": user,
                "label": wanted_table["label"], "in_sidebar": wanted_table["in_sidebar"],
            },
        )
        report.linked[table["title"]] = [len(seen), 0]

    # Was nicht mehr in NocoDB steht oder nicht mehr uebernommen wird, geht mit seinen Zeilen.
    names = [t["title"] for t in tables if t["id"] != cfg["table"] and nocodb_config.table_settings(t["id"])["enabled"]]
    gone = ExternalTable.objects.exclude(name__in=names)
    ExternalRecord.objects.filter(table__in=gone.values_list("name", flat=True)).delete()
    gone.delete()

    wanted = {}   # (Datensatz, Organisation) -> Kontakt (die erste Person)
    for key, record in records.items():
        row_ids = set(direct.get(key, ()))
        for parent in parents.get(key, ()):
            row_ids |= direct.get(parent, set())
        for row_id in sorted(row_ids):
            pair = (record.pk, homes.home[row_id])
            if wanted.get(pair) is None:
                wanted[pair] = person.get(row_id)
        if row_ids:
            report.linked[key[0]][1] += 1

    existing = {(r, str(o)): (pk, c) for pk, r, o, c in
                ExternalLink.objects.values_list("pk", "record_id", "organization_id", "contact_id")}
    ExternalLink.objects.filter(pk__in=[pk for pair, (pk, _) in existing.items() if pair not in wanted]).delete()
    ExternalLink.objects.bulk_create(
        [ExternalLink(record_id=r, organization_id=o, contact_id=c, user=user)
         for (r, o), c in wanted.items() if (r, o) not in existing],
        ignore_conflicts=True,
    )
    moved = [ExternalLink(pk=pk, contact_id=wanted[pair]) for pair, (pk, contact) in existing.items()
             if pair in wanted and wanted[pair] != contact]
    ExternalLink.objects.bulk_update(moved, ["contact"], batch_size=500)


def run(user=None, company=None) -> Report:
    cfg = config()
    report = import_rows(fetch(cfg), user=user, skip=link_fields(cfg), mapping=effective_mapping(nocodb_config.read()["mapping"]),
                         company=company)
    import_linked(cfg, report, user=user)
    return report


# --- Zurueckschreiben (CRM 0.3) ----------------------------------------------


def status_option(status: str, mapping: dict) -> str | None:
    """Die Option in NocoDB fuer einen Status des CRM - die erste, die ihm zugeordnet ist."""
    return next((option for option, value in mapping["status"].items() if value == status), None)


def on_organization_status_changed(sender, organization_id, company_id, old, new, **kwargs) -> None:
    """Empfaenger von `organization_status_changed` - der Status geht in die NocoDB-Zeilen der Organisation."""
    push_status(organization_id, company_id)


def push_status(organization_id, company_id=None) -> str:
    """
    Den Status einer Organisation in **alle** ihre NocoDB-Zeilen schreiben (eine je Person, seit CRM 0.9),
    wenn `write_back` an ist. Nur den Stand ihres Eigentuemers - in seinem Unternehmen wurde sie
    uebernommen; der Stand eines anderen Unternehmens (gemeinsame Kartei) bleibt hier.

    Gibt zurueck, was geschah (fuer Protokoll und Tests): `off`, `skipped`, `ok` oder die Fehlermeldung.
    Danach steht der Status auch in den gespeicherten Zeilen - sonst saehe der naechste Lauf die eigene
    Aenderung als Konflikt.
    """
    stored = nocodb_config.read()
    if not stored.get("write_back"):
        return "off"
    org = Organization.objects.filter(pk=organization_id).only("pk", "company_id", "status", "external_data").first()
    if org is None or (company_id is not None and str(company_id) != str(org.company_id)):
        return "skipped"
    rows = external_rows(org.external_data)
    ids = [int(_row_id(row)) for row in rows if _row_id(row).isdigit()]
    if not ids:
        return "skipped"
    try:
        cfg = config()
    except NocoDBError as error:
        return str(error)
    mapping = effective_mapping(stored.get("mapping"))
    column = mapping["fields"].get("lead.status")
    option = status_option(org.status, mapping)
    if not column or option is None:
        return "skipped"
    try:
        request(
            "PATCH", f"{cfg['url']}/api/v2/tables/{cfg['table']}/records", purpose="crm.nocodb",
            headers={"xc-token": cfg["token"]}, json=[{"Id": i, column: option} for i in ids],
        )
    except OutboundError as error:
        logger.warning("Status nach NocoDB nicht geschrieben (Organisation %s): %s", org.pk, error)
        state = nocodb_config.read_sync()
        nocodb_config.write_sync({**state, "push_error": f"{org.display_id or org.pk}: {error}"})
        return str(error)
    written = [{**row, column: option} if _row_id(row).isdigit() else row for row in rows]
    Organization.objects.filter(pk=org.pk).update(external_data={**(org.external_data or {}), "rows": written})
    return "ok"
