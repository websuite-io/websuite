"""
Was eine KI ueber MCP mit dem CRM tun kann.

CRM-Daten sind gemeinsam: jedes Konto sieht alles, wie in `/api/db`
(`scope="shared"`). Aenderungen laufen ueber die Modelle, also schreibt die
Chronik sich selbst - mit dem Konto als Autor, das den Zugang freigegeben hat
(der MCP-Endpunkt setzt `acting_as`).

Je Unternehmen (CRM 0.8): jedes Werkzeug sieht, was `/api/db` zeigt (`scoped`, getrennte Kartei:
nur die eigenen Unternehmen; `X-Company` waehlt eines), und Status, Quelle, zustaendig, Ansprechpartner
und zuletzt kontaktiert sind der Stand des Unternehmens, in dem der Zugang arbeitet (`states.py`).

Zusatzfelder (Core 1.3.4) an Organisationen und Kontakten kommen ueber den Parameter `custom` -
geprueft wie in `/api/db`, auch die Pflicht: vor dem Speichern (`checked`), damit keine Zeile ohne
Pflichtfeld entsteht.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models import F, Q
from django.utils import timezone

from ninja.errors import HttpError

from core.backend.database import companies
from core.backend.database.custom_fields_mcp import CUSTOM, checked, written
from core.backend.database.db_api import base_queryset
from core.backend.database.errors import DataRuleError, integrity_message
from core.backend.database.tables import computed_alias
from core.backend.registry import TABLES, McpTool, McpToolError

from . import states
from .models import STATUSES as STATUS_CHOICES, Activity, Contact, Organization
from core.backend.i18n import tr

STATUSES = dict(STATUS_CHOICES)
LOGGABLE = {Activity.CALL: "Anruf", Activity.EMAIL: "E-Mail", Activity.NOTE: "Notiz"}


def text(arguments: dict, name: str, limit: int, required=False) -> str:
    value = arguments.get(name)
    if value is None or value == "":
        if required:
            raise McpToolError(tr("{name} fehlt.", name=name))
        return ""
    if not isinstance(value, str):
        raise McpToolError(tr("{name} muss Text sein.", name=name))
    return value.strip()[:limit]


def write_state(org: Organization, user, values: dict) -> None:
    """Den Stand im Unternehmen setzen, in dem der Zugang arbeitet - wie `/api/db` (`states.write`)."""
    try:
        states.write(org, states.target_company(org.company_id, user), values, author=user)
    except DataRuleError as exc:
        raise McpToolError(str(exc)) from exc


def find(source, pk, label):
    """Eine Zeile nach id - `source` ist ein Modell oder schon eine Abfrage."""
    queryset = source.objects.all() if hasattr(source, "objects") else source
    row = queryset.filter(pk=pk).first() if pk else None
    if row is None:
        raise McpToolError(tr("{label} mit der id {pk} gibt es nicht. Erst crm_search aufrufen.", label=label, pk=repr(pk)))
    return row


def scoped(name: str, user):
    """Was das Konto in dieser Tabelle sieht - dieselbe Grenze wie `/api/db`, samt Stand je Unternehmen."""
    return base_queryset(TABLES[name], user)


def state(o: Organization, name: str):
    """Ein Feld des Stands im Unternehmen, in dem der Zugang arbeitet (`states.compute`)."""
    alias = computed_alias(name)
    return getattr(o, alias) if hasattr(o, alias) else getattr(o, name)


def org_out(o: Organization) -> dict:
    status = state(o, "status")
    return {
        "id": str(o.id), "display_id": o.display_id, "name": o.name, "kind": o.kind,
        "city": o.city, "email": o.email, "website": o.website, "phone": o.phone_display,
        # Seit CRM 0.7 fuehrt die Organisation den Status; gesetzt wird er mit `crm_update_organization`.
        # Seit CRM 0.8 der des Unternehmens (leer: dort ohne Status).
        "status": status, "status_label": STATUSES.get(status, status), "company": o.company.name,
    }


def org_list_out(o: Organization) -> dict:
    """Fuer die Liste: dazu Quelle, zustaendig, zuletzt kontaktiert und der Ansprechpartner."""
    contact_id = state(o, "contact_id")
    contact = Contact.objects.filter(pk=contact_id).first() if contact_id else None
    contacted = state(o, "last_contacted_at")
    return {
        **org_out(o), "source": state(o, "source"),
        "assigned_to": state(o, "assigned_to_username") or None,
        "last_contacted_at": contacted.isoformat() if contacted else None,
        "contact": contact_out(contact) if contact else None,
    }


def contact_out(c: Contact) -> dict:
    return {
        "id": str(c.id), "display_id": c.display_id, "organization_id": str(c.organization_id),
        "name": f"{c.first_name} {c.last_name}".strip(), "role": c.role, "email": c.email, "phone": c.phone_display,
    }



def activity_out(a: Activity) -> dict:
    return {
        "id": str(a.id), "kind": a.kind, "occurred_at": a.occurred_at.isoformat(), "summary": a.summary,
        "notes": a.notes, "reached": a.reached, "appointment": a.appointment,
        "author": a.user.get_username() if a.user_id else None,
    }


def phone_parts(arguments: dict) -> dict:
    """Telefon nur in Teilen - nie als Freitext, siehe `phone.py`."""
    out = {}
    for name in ("phone_country", "phone_area", "phone_number", "phone_extension"):
        if arguments.get(name):
            out[name] = text(arguments, name, 15)
    return out


def saved(row):
    try:
        row.save()
    except IntegrityError as exc:  # auch `DataRuleError` (Status, Ansprechpartner) - wie `/api/db`
        raise McpToolError(integrity_message(exc)) from exc
    return row


def status_of(arguments: dict) -> str:
    status = arguments.get("status")
    if status not in STATUSES:
        raise McpToolError(tr("Unbekannter Status. Erlaubt: {value}", value=list(STATUSES)))
    return status


def account(username):
    """Ein Konto nach Benutzername - leer heisst niemand."""
    if not username:
        return None
    user = get_user_model().objects.filter(username=username).first()
    if user is None:
        raise McpToolError(tr("Kein Konto namens {username}.", username=repr(username)))
    return user


# --- Lesen -------------------------------------------------------------------


def crm_search(user, arguments):
    query = text(arguments, "query", 200, required=True)
    limit = min(int(arguments.get("limit") or 10), 50)
    orgs = scoped("crm_organizations", user).filter(
        Q(name__icontains=query) | Q(city__icontains=query) | Q(email__icontains=query) | Q(display_id__iexact=query)
    )[:limit]
    contacts = scoped("crm_contacts", user).filter(
        Q(first_name__icontains=query) | Q(last_name__icontains=query) | Q(email__icontains=query)
        | Q(display_id__iexact=query)
    ).select_related("organization")[:limit]
    return {
        "organizations": [org_out(o) for o in orgs],
        "contacts": [contact_out(c) for c in contacts],
    }


def crm_list_organizations(user, arguments):
    """Die eine Liste (CRM 0.7): Organisationen nach Status, zustaendig und letztem Kontakt."""
    orgs = scoped("crm_organizations", user)
    statuses = arguments.get("status")
    if statuses:
        statuses = [statuses] if isinstance(statuses, str) else statuses
        if not isinstance(statuses, list) or any(s not in STATUSES for s in statuses):
            raise McpToolError(tr("Unbekannter Status. Erlaubt: {value}", value=list(STATUSES)))
        orgs = orgs.filter(**{f"{computed_alias('status')}__in": statuses})
    contacted = computed_alias("last_contacted_at")
    if arguments.get("assigned_to_me"):
        orgs = orgs.filter(**{computed_alias("assigned_to_id"): user.pk})
    if arguments.get("not_contacted_days"):
        cutoff = timezone.now() - timedelta(days=int(arguments["not_contacted_days"]))
        orgs = orgs.filter(Q(**{f"{contacted}__isnull": True}) | Q(**{f"{contacted}__lt": cutoff}))
    limit = min(int(arguments.get("limit") or 25), 100)
    ordered = orgs.order_by(F(contacted).asc(nulls_first=True), "name")
    return {"organizations": [org_list_out(o) for o in ordered[:limit]]}


def crm_get_organization(user, arguments):
    org = find(scoped("crm_organizations", user), arguments.get("organization_id"), "Eine Organisation")
    contacted = state(org, "last_contacted_at")
    contact_id = state(org, "contact_id")
    return {
        **org_out(org),
        "custom": written("crm_organizations", org, {}),
        "street": org.street, "postal_code": org.postal_code, "country": org.country, "notes": org.notes,
        "source": state(org, "source"), "assigned_to": state(org, "assigned_to_username") or None,
        "last_contacted_at": contacted.isoformat() if contacted else None,
        "contact_id": str(contact_id) if contact_id else None,
        "contacts": [contact_out(c) for c in org.contacts.all()],
        "activities": [activity_out(a) for a in scoped("crm_activities", user).filter(organization=org)
                       .select_related("user").order_by("-occurred_at")[:20]],
    }


# --- Schreiben ---------------------------------------------------------------


def crm_create_organization(user, arguments):
    custom = checked("crm_organizations", arguments, user, creating=True)
    try:
        # Je Unternehmen (CRM 0.8): `company_id` nur eines, das der Zugang sieht; sonst das gewaehlte.
        company = companies.creation_company(user, arguments.get("company_id") or None)
    except HttpError as error:
        raise McpToolError(error.message) from error
    org = saved(Organization(
        user=user, company=company, name=text(arguments, "name", 200, required=True), kind=text(arguments, "kind", 60),
        street=text(arguments, "street", 200), postal_code=text(arguments, "postal_code", 20),
        city=text(arguments, "city", 100), country=text(arguments, "country", 60),
        website=text(arguments, "website", 300), email=text(arguments, "email", 254),
        notes=text(arguments, "notes", 5000), **phone_parts(arguments),
    ))
    return {**org_out(org), "custom": written("crm_organizations", org, custom)}


def crm_create_contact(user, arguments):
    org = find(scoped("crm_organizations", user), arguments.get("organization_id"), "Eine Organisation")
    custom = checked("crm_contacts", arguments, user, creating=True)
    contact = saved(Contact(
        user=user, organization=org, first_name=text(arguments, "first_name", 100),
        last_name=text(arguments, "last_name", 100), role=text(arguments, "role", 100),
        email=text(arguments, "email", 254), notes=text(arguments, "notes", 5000), **phone_parts(arguments),
    ))
    return {**contact_out(contact), "custom": written("crm_contacts", contact, custom)}


def crm_update_organization(user, arguments):
    """
    Status, Quelle, zustaendig und Ansprechpartner der Organisation - ueber `save()` wie `/api/db`:
    das Modell prueft Status und Ansprechpartner, die Chronik schreibt sich, Signal und Webhook gehen.
    """
    org = find(scoped("crm_organizations", user), arguments.get("organization_id"), "Eine Organisation")
    values = {}
    if "status" in arguments:
        values["status"] = status_of(arguments)
    if "source" in arguments:
        values["source"] = text(arguments, "source", 100)
    if "assigned_to" in arguments:
        found = account(arguments["assigned_to"])
        values["assigned_to_id"] = found.pk if found else None
    if "contact_id" in arguments:
        contact_id = arguments["contact_id"]
        values["contact_id"] = find(Contact.objects.filter(organization=org), contact_id,
                                    "Einen Kontakt dieser Organisation").pk if contact_id else None
    custom = checked("crm_organizations", arguments, user, creating=False)
    # Der Stand des Unternehmens, in dem der Zugang arbeitet (CRM 0.8) - Chronik, Signal, Webhook.
    write_state(org, user, values)
    fresh = scoped("crm_organizations", user).get(pk=org.pk)
    return {**org_list_out(fresh), "custom": written("crm_organizations", fresh, custom)}


def crm_log_activity(user, arguments):
    kind = arguments.get("kind") or Activity.NOTE
    if kind not in LOGGABLE:
        raise McpToolError(tr("kind muss eines von {value} sein.", value=list(LOGGABLE)))
    org = find(scoped("crm_organizations", user), arguments.get("organization_id"), "Eine Organisation")
    contact = find(Contact.objects.filter(organization=org), arguments["contact_id"],
                   "Einen Kontakt dieser Organisation") if arguments.get("contact_id") else None
    activity = saved(Activity(
        user=user, organization=org, contact=contact, kind=kind,
        summary=text(arguments, "summary", 300) or LOGGABLE[kind], notes=text(arguments, "notes", 10000),
        reached=arguments.get("reached") if kind == Activity.CALL else None,
        appointment=arguments.get("appointment") if kind == Activity.CALL else None,
    ))
    return activity_out(activity)


# --- Anmeldung ---------------------------------------------------------------

# --- CRM 0.8: Dubletten und Wiedervorlagen ---------------------------------------------------------
# Zusammenfuehren gibt es ueber MCP bewusst nicht: es laesst sich nicht rueckgaengig machen und
# braucht die Wahl je Feld eines Menschen (Oberflaeche, `/api/crm/merge`).


def crm_find_duplicates(user, arguments):
    from . import duplicates

    organization_id = text(arguments, "organization_id", 40) or None
    if organization_id:
        find(scoped("crm_organizations", user), organization_id, "Organisation")
    limit = max(1, min(int(arguments.get("limit") or 20), 100))
    return {"pairs": duplicates.candidates(user, limit=limit, organization_id=organization_id)}


def _followup(f) -> dict:
    return {"id": str(f.pk), "title": f.title, "kind": f.kind, "notes": f.notes,
            "due_at": f.due_at.isoformat(), "done_at": f.done_at.isoformat() if f.done_at else None,
            "organization_id": str(f.organization_id), "organization_name": f.organization.name,
            "contact_id": str(f.contact_id) if f.contact_id else None,
            "assigned_to": f.assigned_to.get_username() if f.assigned_to_id else ""}


def crm_list_followups(user, arguments):
    from .followups import end_of_today

    rows = scoped("crm_followups", user).select_related("organization", "assigned_to")
    if not arguments.get("include_done"):
        rows = rows.filter(done_at__isnull=True)
    if arguments.get("mine", True):
        rows = rows.filter(Q(assigned_to=user) | Q(assigned_to__isnull=True, user=user))
    if arguments.get("due_today"):
        rows = rows.filter(due_at__lt=end_of_today())
    if arguments.get("organization_id"):
        rows = rows.filter(organization_id=find(scoped("crm_organizations", user),
                                                text(arguments, "organization_id", 40), "Organisation").pk)
    limit = max(1, min(int(arguments.get("limit") or 50), 200))
    return {"followups": [_followup(f) for f in rows.order_by("due_at")[:limit]]}


def crm_create_followup(user, arguments):
    from django.utils.dateparse import parse_date, parse_datetime

    from .models import FollowUp

    org = find(scoped("crm_organizations", user), text(arguments, "organization_id", 40, required=True), "Organisation")
    raw = text(arguments, "due_at", 40, required=True)
    from datetime import datetime, time

    day = None if parse_datetime(raw) else parse_date(raw)
    due = parse_datetime(raw) or (datetime.combine(day, time(9)) if day else None)
    if due is None:
        raise McpToolError(tr("due_at als Datum oder Zeitpunkt (2026-11-03 oder 2026-11-03T10:00)."))
    if timezone.is_naive(due):
        due = timezone.make_aware(due)
    contact = None
    if arguments.get("contact_id"):
        contact = find(scoped("crm_contacts", user).filter(organization=org), text(arguments, "contact_id", 40), "Kontakt")
    assigned = user
    if arguments.get("assigned_to"):
        assigned = get_user_model().objects.filter(username=text(arguments, "assigned_to", 150), is_active=True).first()
        if assigned is None:
            raise McpToolError(tr("Kein Konto namens {username}.", username=arguments.get("assigned_to")))
    kind = text(arguments, "kind", 10) or FollowUp.CALL
    try:
        row = FollowUp.objects.create(
            user=user, organization=org, contact=contact, kind=kind, title=text(arguments, "title", 200, required=True),
            notes=text(arguments, "notes", 5000), due_at=due, assigned_to=assigned,
            company_id=states.target_company(org.company_id, user))
    except DataRuleError as exc:
        raise McpToolError(str(exc)) from exc
    return _followup(row)


def crm_complete_followup(user, arguments):
    row = find(scoped("crm_followups", user).select_related("organization", "assigned_to"),
               text(arguments, "followup_id", 40, required=True), "Wiedervorlage")
    if row.done_at is None:
        row.done_at = timezone.now()
        if arguments.get("notes"):
            row.notes = text(arguments, "notes", 5000)
        row.save()
    return _followup(row)


ID = {"type": "string", "description": "UUID"}
STATUS = {"type": "string", "enum": list(STATUSES), "description": "; ".join(f"{k} = {v}" for k, v in STATUSES.items())}
PHONE = {
    "phone_country": {"type": "string", "description": "z. B. +49"},
    "phone_area": {"type": "string", "description": "Vorwahl ohne führende 0, z. B. 30"},
    "phone_number": {"type": "string", "description": "nur Ziffern"},
    "phone_extension": {"type": "string"},
}

TOOLS = [
    McpTool(
        name="crm_search", title="CRM durchsuchen",
        description="Organisationen und Kontakte nach Name, Ort, E-Mail oder Kennung (O12, O12M3) suchen.",
        input_schema={"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}}, "required": ["query"]},
        handler=crm_search,
    ),
    McpTool(
        name="crm_list_organizations", title="Organisationen auflisten",
        description="Die Liste des CRM: Organisationen mit Status (Lead, Quali-Call … Kunde), Ansprechpartner und "
                    "Zuständigkeit. Filtern nach einem oder mehreren Status, nur meine, oder seit N Tagen nicht "
                    "kontaktiert. Am längsten nicht kontaktiert zuerst.",
        input_schema={"type": "object", "properties": {
            "status": {"anyOf": [STATUS, {"type": "array", "items": STATUS}]}, "assigned_to_me": {"type": "boolean"},
            "not_contacted_days": {"type": "integer"}, "limit": {"type": "integer"},
        }},
        handler=crm_list_organizations,
    ),
    McpTool(
        name="crm_get_organization", title="Organisation lesen",
        description="Eine Organisation mit Status, Ansprechpartner, Kontakten und Chronik. Ändern mit crm_update_organization.",
        input_schema={"type": "object", "properties": {"organization_id": ID}, "required": ["organization_id"]},
        handler=crm_get_organization,
    ),
    McpTool(
        name="crm_create_organization", title="Organisation anlegen", writes=True,
        description="Eine Firma anlegen. Telefon nur in Teilen (Land, Vorwahl ohne 0, Nummer). Zusatzfelder "
                    "(auch Pflichtfelder) in custom.",
        input_schema={"type": "object", "properties": {
            "name": {"type": "string"}, "kind": {"type": "string"}, "street": {"type": "string"},
            "postal_code": {"type": "string"}, "city": {"type": "string"}, "country": {"type": "string"},
            "website": {"type": "string"}, "email": {"type": "string"}, "notes": {"type": "string"}, **PHONE,
            "custom": CUSTOM,
            "company_id": {"type": "string", "description": "Unternehmen (bei mehreren); ohne: das gewählte"},
        }, "required": ["name"]},
        handler=crm_create_organization,
    ),
    McpTool(
        name="crm_create_contact", title="Kontakt anlegen", writes=True,
        description="Eine Person bei einer Organisation anlegen. Zusatzfelder (auch Pflichtfelder) in custom.",
        input_schema={"type": "object", "properties": {
            "organization_id": ID, "first_name": {"type": "string"}, "last_name": {"type": "string"},
            "role": {"type": "string"}, "email": {"type": "string"}, "notes": {"type": "string"}, **PHONE,
            "custom": CUSTOM,
        }, "required": ["organization_id"]},
        handler=crm_create_contact,
    ),
    McpTool(
        name="crm_update_organization", title="Organisation ändern", writes=True,
        description="Status, Quelle, Zuteilung (Benutzername, leer = niemand) oder Ansprechpartner (contact_id eines "
                    "Kontakts dieser Organisation, leer = keiner) oder Zusatzfelder (custom) ändern. Ein Statuswechsel "
                    "landet in der Chronik.",
        input_schema={"type": "object", "properties": {
            "organization_id": ID, "status": STATUS, "source": {"type": "string"},
            "assigned_to": {"type": "string"}, "contact_id": ID, "custom": CUSTOM,
        }, "required": ["organization_id"]},
        handler=crm_update_organization,
    ),
    McpTool(
        name="crm_log_activity", title="Anruf, E-Mail oder Notiz eintragen", writes=True,
        description="Einen Eintrag in die Chronik einer Organisation schreiben, auf Wunsch an einem ihrer Kontakte. "
                    "Ein Anruf setzt 'zuletzt kontaktiert' an der Organisation.",
        input_schema={"type": "object", "properties": {
            "kind": {"type": "string", "enum": list(LOGGABLE)}, "organization_id": ID, "contact_id": ID,
            "summary": {"type": "string"}, "notes": {"type": "string"},
            "reached": {"type": "boolean", "description": "nur bei Anrufen"},
            "appointment": {"type": "boolean", "description": "nur bei Anrufen: Termin vereinbart"},
        }, "required": ["kind", "organization_id"]},
        handler=crm_log_activity,
    ),
    McpTool(
        name="crm_find_duplicates", title="Mögliche Dubletten finden",
        description="Paare von Organisationen, die dieselbe Firma sein könnten - mit Punktzahl (bis 100) und Grund "
                    "(email, name, phone, domain). Mit organization_id nur die einer Organisation. Zusammenführen "
                    "geht nur in der Oberfläche.",
        input_schema={"type": "object", "properties": {"organization_id": ID, "limit": {"type": "integer"}}},
        handler=crm_find_duplicates,
    ),
    McpTool(
        name="crm_list_followups", title="Wiedervorlagen auflisten",
        description="Offene Wiedervorlagen (am … wieder anrufen), früheste zuerst. Ohne Angabe nur meine; "
                    "due_today: bis heute fällig (auch überfällige); include_done: auch erledigte.",
        input_schema={"type": "object", "properties": {
            "mine": {"type": "boolean"}, "due_today": {"type": "boolean"}, "include_done": {"type": "boolean"},
            "organization_id": ID, "limit": {"type": "integer"}}},
        handler=crm_list_followups,
    ),
    McpTool(
        name="crm_create_followup", title="Wiedervorlage anlegen", writes=True,
        description="Eine Wiedervorlage an einer Organisation: title, due_at (Datum oder Zeitpunkt), kind "
                    "(call, email, task), auf Wunsch contact_id, assigned_to (Benutzername, sonst ich) und notes.",
        input_schema={"type": "object", "properties": {
            "organization_id": ID, "title": {"type": "string"}, "due_at": {"type": "string"},
            "kind": {"type": "string", "enum": ["call", "email", "task"]}, "contact_id": ID,
            "assigned_to": {"type": "string"}, "notes": {"type": "string"}},
            "required": ["organization_id", "title", "due_at"]},
        handler=crm_create_followup,
    ),
    McpTool(
        name="crm_complete_followup", title="Wiedervorlage erledigen", writes=True,
        description="Eine Wiedervorlage als erledigt markieren - sie steht dann in der Chronik der Organisation.",
        input_schema={"type": "object", "properties": {"followup_id": ID, "notes": {"type": "string"}},
                      "required": ["followup_id"]},
        handler=crm_complete_followup,
    ),
]
