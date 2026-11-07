"""
Was eine KI über MCP mit den Tickets tun kann.

Die Tickets sind gemeinsam: jedes Konto sieht alle. Änderungen laufen über die Modelle,
also schreibt der Verlauf sich selbst - mit dem Konto als Autor, das den Zugang
freigegeben hat (`acting_as` am MCP-Endpunkt). Eine Organisation sucht man mit
`crm_search`; hier wird nur ihre id gebraucht.

Zusatzfelder (Core 1.3.4) kommen ueber `custom` - geprueft wie in `/api/db`, die Pflicht
eingeschlossen (MCP ist ein Weg des Teams). Tickets aus dem Portal, aus Formularen der Webseite und
aus Abgleichen pruefen die Pflicht nicht - sie kennen die Felder nicht (`custom_fields.py`).

Je Unternehmen (Core 1.3.5, Stufe 3): jedes Werkzeug sieht, was `/api/db` zeigt (`X-Company` waehlt
eines); ein neues Ticket kommt ins gewaehlte Unternehmen, unter „Alle“ ins genannte (`company_id`).
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import Q
from ninja.errors import HttpError

from core.backend.database import companies
from core.backend.database.custom_fields_mcp import CUSTOM, checked, written
from core.backend.database.errors import DataRuleError
from core.backend.registry import McpTool, McpToolError
from modules.crm.public import visible_organizations

from .api import add_comment, visible_tickets
from .models import Ticket, TicketEvent
from core.backend.i18n import tr

STATUSES = dict(Ticket.STATUSES)
PRIORITIES = dict(Ticket.PRIORITIES)


def text(arguments: dict, name: str, limit: int, required=False) -> str:
    value = arguments.get(name)
    if value is None or value == "":
        if required:
            raise McpToolError(tr("{name} fehlt.", name=name))
        return ""
    if not isinstance(value, str):
        raise McpToolError(tr("{name} muss Text sein.", name=name))
    return value.strip()[:limit]


def ticket_out(ticket: Ticket) -> dict:
    return {
        "id": str(ticket.id), "number": ticket.display_id, "title": ticket.title,
        "description": ticket.description, "status": ticket.status, "status_label": STATUSES[ticket.status],
        "priority": ticket.priority,
        "organization": {"id": str(ticket.organization_id), "name": ticket.organization.name} if ticket.organization_id else None,
        "contact_id": str(ticket.contact_id) if ticket.contact_id else None,
        "assigned_to": ticket.assigned_to.get_username() if ticket.assigned_to_id else None,
        "updated_at": ticket.updated_at.isoformat(), "company": ticket.company.name,
    }


def event_out(event: TicketEvent) -> dict:
    return {
        "kind": event.kind, "at": event.created_at.isoformat(), "body": event.body,
        "status_from": event.status_from, "status_to": event.status_to, "changes": event.changes,
        "author": event.user.get_username() if event.user_id else None,
        "public": event.public, "from_customer": event.from_customer,
    }


def find(user, pk) -> Ticket:
    """Nach id oder Nummer (`O3305T12`; `T12` nur, wenn es genau ein solches Ticket gibt) - unter dem, was das Konto sieht."""
    value = str(pk or "").strip()
    query = visible_tickets(user).select_related("organization", "assigned_to")
    # Erst genau, dann ohne Groß/Klein nur, wenn es genau eines gibt - nie „irgendeines“.
    ticket = query.filter(display_id=value).first() if value else None
    if ticket is not None:
        return ticket
    hits = list(query.filter(display_id__iexact=value)[:2]) if value else []
    if len(hits) == 1:
        return hits[0]
    if value[:1] in ("T", "t") and value[1:].isdigit():
        hits = list(query.filter(number=int(value[1:]))[:2])
        ticket = hits[0] if len(hits) == 1 else None
    else:
        try:
            ticket = query.filter(pk=value).first()
        except Exception:  # keine UUID
            ticket = None
    if ticket is None:
        raise McpToolError(tr("Ein Ticket {value} gibt es nicht. Erst tickets_list aufrufen.", value=repr(value)))
    return ticket


def person(username):
    if not username:
        return None
    found = get_user_model().objects.filter(username=username).first()
    if found is None:
        raise McpToolError(tr("Kein Konto namens {username}.", username=repr(username)))
    return found


def tickets_list(user, arguments):
    query = visible_tickets(user).select_related("organization", "assigned_to")
    status = arguments.get("status")
    if status:
        if status not in STATUSES:
            raise McpToolError(tr("status muss eines von {value} sein.", value=list(STATUSES)))
        query = query.filter(status=status)
    elif not arguments.get("include_done"):
        query = query.exclude(status=Ticket.DONE)
    if arguments.get("assigned_to_me"):
        query = query.filter(assigned_to=user)
    if arguments.get("organization_id"):
        query = query.filter(organization_id=arguments["organization_id"])
    q = text(arguments, "query", 200)
    if q:
        query = query.filter(Q(title__icontains=q) | Q(description__icontains=q) | Q(organization__name__icontains=q))
    limit = max(1, min(int(arguments.get("limit") or 25), 100))
    return {"tickets": [ticket_out(t) for t in query[:limit]]}


def tickets_get(user, arguments):
    ticket = find(user, arguments.get("ticket_id"))
    return {**ticket_out(ticket), "custom": written("tickets_tickets", ticket, {}), "history": [event_out(e) for e in ticket.events.select_related("user")]}


def tickets_create(user, arguments):
    organization_id = arguments.get("organization_id") or None
    if organization_id:
        try:
            known = visible_organizations(user).filter(pk=organization_id).exists()
        except (ValueError, ValidationError):
            known = False
        if not known:
            raise McpToolError(tr("Diese Organisation gibt es nicht. Erst crm_search aufrufen."))
    priority = arguments.get("priority") or "normal"
    if priority not in PRIORITIES:
        raise McpToolError(tr("priority muss eines von {value} sein.", value=list(PRIORITIES)))
    try:
        # Je Unternehmen: `company_id` nur eines, das der Zugang sieht; sonst das gewaehlte.
        company = companies.creation_company(user, arguments.get("company_id") or None)
    except HttpError as error:
        raise McpToolError(error.message) from error
    custom = checked("tickets_tickets", arguments, user, creating=True)
    ticket = Ticket(
        user=user, company=company, title=text(arguments, "title", 300, required=True),
        description=text(arguments, "description", 20000), priority=priority,
        organization_id=organization_id, assigned_to=person(arguments.get("assigned_to")),
    )
    # Das Projekt (Nummern Stufe 3) - ohne ordnet `projekte.tickets` das Ticket dem Projekt
    # „Support“ der Organisation zu, wie auf jedem anderen Weg.
    ticket.project_id = text(arguments, "project_id", 60) or None
    try:
        ticket.save()
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return {**ticket_out(ticket), "custom": written("tickets_tickets", ticket, custom)}


def tickets_update(user, arguments):
    ticket = find(user, arguments.get("ticket_id"))
    if "status" in arguments:
        if arguments["status"] not in STATUSES:
            raise McpToolError(tr("status muss eines von {value} sein.", value=list(STATUSES)))
        ticket.status = arguments["status"]
    if "priority" in arguments:
        if arguments["priority"] not in PRIORITIES:
            raise McpToolError(tr("priority muss eines von {value} sein.", value=list(PRIORITIES)))
        ticket.priority = arguments["priority"]
    if "title" in arguments:
        ticket.title = text(arguments, "title", 300, required=True)
    if "assigned_to" in arguments:
        ticket.assigned_to = person(arguments["assigned_to"])
    custom = checked("tickets_tickets", arguments, user, creating=False)
    try:
        ticket.save()
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return {**ticket_out(ticket), "custom": written("tickets_tickets", ticket, custom)}


def tickets_comment(user, arguments):
    ticket = find(user, arguments.get("ticket_id"))
    try:
        add_comment(ticket, user, text(arguments, "body", 20000, required=True), public=arguments.get("public") is True)
    except ValueError as error:
        raise McpToolError(str(error)) from error
    return {"ok": True, "ticket": ticket.display_id}


# --- Anmeldung ---------------------------------------------------------------

TICKET = {"type": "string", "description": "UUID oder Nummer wie T12"}
STATUS = {"type": "string", "enum": list(STATUSES), "description": "; ".join(f"{k} = {v}" for k, v in STATUSES.items())}
PRIORITY = {"type": "string", "enum": list(PRIORITIES)}

TOOLS = [
    McpTool(
        name="tickets_list", title="Tickets auflisten",
        description="Tickets filtern: nach Status, Organisation, nur meine oder Suchtext. Ohne Status nur offene.",
        input_schema={"type": "object", "properties": {
            "status": STATUS, "include_done": {"type": "boolean"}, "assigned_to_me": {"type": "boolean"},
            "organization_id": {"type": "string"}, "query": {"type": "string"}, "limit": {"type": "integer"},
        }},
        handler=tickets_list,
    ),
    McpTool(
        name="tickets_get", title="Ticket lesen",
        description="Ein Ticket mit dem ganzen Verlauf (Kommentare, Statuswechsel, Änderungen).",
        input_schema={"type": "object", "properties": {"ticket_id": TICKET}, "required": ["ticket_id"]},
        handler=tickets_get,
    ),
    McpTool(
        name="tickets_create", title="Ticket anlegen", writes=True,
        description="Ein Ticket anlegen, optional an einer Organisation aus dem CRM (id über crm_search) und an einem ihrer Projekte. Zusatzfelder (auch Pflichtfelder) in custom.",
        input_schema={"type": "object", "properties": {
            "title": {"type": "string"}, "description": {"type": "string"}, "priority": PRIORITY,
            "organization_id": {"type": "string"}, "assigned_to": {"type": "string", "description": "Benutzername"},
            "project_id": {"type": "string", "description": "id eines Projekts der Organisation (projekte_list) - ohne kommt es ins Projekt „Support“"},
            "company_id": {"type": "string", "description": "Unternehmen, wenn der Zugang mehrere sieht - ohne das gewählte"},
            "custom": CUSTOM,
        }, "required": ["title"]},
        handler=tickets_create,
    ),
    McpTool(
        name="tickets_update", title="Ticket ändern", writes=True,
        description="Status, Priorität, Titel, Zuteilung oder Zusatzfelder (custom) ändern. Leeres assigned_to hebt die Zuteilung auf.",
        input_schema={"type": "object", "properties": {
            "ticket_id": TICKET, "status": STATUS, "priority": PRIORITY, "title": {"type": "string"},
            "assigned_to": {"type": "string"}, "custom": CUSTOM,
        }, "required": ["ticket_id"]},
        handler=tickets_update,
    ),
    McpTool(
        name="tickets_comment", title="Ticket kommentieren", writes=True,
        description="Einen Kommentar in den Verlauf eines Tickets schreiben - eine interne Notiz, mit public=true eine Antwort, die der Kunde im Portal liest.",
        input_schema={"type": "object", "properties": {"ticket_id": TICKET, "body": {"type": "string"}, "public": {"type": "boolean"}},
                      "required": ["ticket_id", "body"]},
        handler=tickets_comment,
    ),
]
