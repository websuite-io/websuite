"""
`/api/tickets` - was über `/api/db` nicht geht.

Kommentare schreiben: der Verlauf ist über `/api/db` nur lesbar, damit niemand einen
Eintrag ändert oder löscht. Jedes Konto des Teams darf kommentieren - als interne Notiz
oder als Antwort an den Kunden (`public`). Kunden kommen hier nicht hin (Portal-Konten
erreichen nur das Portal); sie schreiben über `public/`.

Je Unternehmen (Core 1.3.5, Stufe 3): ein Ticket eines Unternehmens, das das Konto gerade nicht
sieht, gibt es hier nicht (404) - dieselbe Grenze wie `/api/db` (`visible_tickets`).
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.security import django_auth

from core.backend.platform.uploads import upload_limit

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES

from .models import Ticket, TicketEvent
from .sources import current_source, from_request
from core.backend.i18n import tr

router = Router(auth=django_auth)

MAX_COMMENT = 20_000


def visible_tickets(user):
    """Die Tickets, die dieses Konto sieht - die seiner Unternehmen bzw. des gewaehlten, wie `/api/db`."""
    return base_queryset(TABLES["tickets_tickets"], user)


def event_out(event: TicketEvent) -> dict:
    return {
        "id": str(event.id), "user_id": event.user_id, "created_at": event.created_at.isoformat(),
        "ticket_id": str(event.ticket_id), "kind": event.kind, "body": event.body,
        "status_from": event.status_from, "status_to": event.status_to, "changes": event.changes,
        "public": event.public, "from_customer": event.from_customer, "author_name": event.author_name,
        "source": event.source, "merged_from": event.merged_from,
    }


def add_comment(ticket: Ticket, user, body: str, *, public: bool = False) -> TicketEvent:
    """`public`: eine Antwort, die der Kunde im Portal liest. Was ein Kunde schreibt, ist immer öffentlich."""
    from core.backend.platform.portal import is_portal

    body = (body or "").strip()
    if not body:
        raise ValueError(tr("Der Kommentar ist leer."))
    customer = is_portal(user)
    event = TicketEvent.objects.create(
        ticket=ticket, user=user, kind=TicketEvent.COMMENT, body=body[:MAX_COMMENT],
        public=bool(public) or customer, from_customer=customer, source=current_source(),
    )
    # Ein Kommentar ist Bewegung am Ticket - oben in der Liste.
    Ticket.objects.filter(pk=ticket.pk).update(updated_at=event.created_at)
    return event


# --- Fristen (Ticket 0.5) ------------------------------------------------------------


@router.get("/sla")
def get_sla(request):
    """
    Die Fristen je Prioritaet - fuer die Ampel in Liste und Ticket, jedes Konto des Teams: die
    gemeinsamen und unter `companies` die eigenen der Unternehmen, die das Konto sieht (Stufe 6).
    """
    from core.backend.database import companies

    from .sla import for_companies

    return for_companies(companies.visible_ids(request.user))


def _sla_company(request, value, *, write: bool = False):
    from core.backend.database import companies

    if not request.user.is_staff:
        raise HttpError(403, tr("Die Fristen legt ein Administrator fest."))
    return companies.settings_company(request.user, value, write=write)


@router.get("/sla/settings")
def get_sla_settings(request, company_id: str = ""):
    """
    Zum Einstellen: die Fristen fuer alle (`company_id` leer) oder fuer ein Unternehmen - `own` sagt,
    ob es eigene hat (sonst stehen hier die gemeinsamen, die fuer es gelten).
    """
    from .models import TicketSla
    from .sla import settings_out

    from core.backend.database import companies

    company = _sla_company(request, company_id)
    own = TicketSla.own(company)
    visible = set(companies.visible_ids(request.user))
    return {**settings_out(own or TicketSla.shared()), "company_id": company, "own": own is not None,
            "own_companies": sorted(TicketSla.own_companies() & visible),
            "shared_allowed": companies.belongs_to_all(request.user)}


@router.put("/sla")
def put_sla(request, body: dict = Body(...)):
    """`company_id` leer: fuer alle (nur wer zu allen Unternehmen gehoert), sonst fuer dieses Unternehmen."""
    from .models import TicketSla
    from .sla import clean_targets, settings_out

    company = _sla_company(request, body.get("company_id"), write=True)
    from .sla import clean_hours, request_refresh

    try:
        targets = clean_targets(body.get("targets"))
        hours = clean_hours(body.get("hours")) if "hours" in body else None
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    sla = TicketSla.editable(company)
    sla.enabled, sla.targets = body.get("enabled") is True, targets
    if hours is not None:
        sla.hours = hours
    sla.save()
    queued = request_refresh(company)
    return {**settings_out(sla), "company_id": company, "own": company is not None, "refresh_queued": queued}


@router.delete("/sla")
def use_shared_sla(request, company_id: str = ""):
    """Ein Unternehmen nimmt wieder die gemeinsamen Fristen - seine eigenen gehen."""
    from .models import TicketSla
    from .sla import settings_out

    company = _sla_company(request, company_id)
    if company is None:
        raise HttpError(400, tr("Die gemeinsamen Fristen lassen sich nicht entfernen."))
    from .sla import request_refresh

    TicketSla.use_shared(company)
    queued = request_refresh(company)
    return {**settings_out(TicketSla.shared()), "company_id": company, "own": False, "refresh_queued": queued}


# --- Kategorien, Warteschlangen, Textbausteine (Ticket 0.6) --------------------------------


def _scoped(model, company_ids) -> dict:
    """Fuer das Team: die gemeinsamen Einstellungen und die eigenen der Unternehmen, die das Konto sieht."""
    own = model.objects.filter(company_id__in=list(company_ids)).exclude(pk=1)
    return {"shared": model.shared(), "companies": {str(row.company_id): row for row in own}}


@router.get("/routing")
def get_routing(request):
    """Kategorien und Warteschlangen fuer Liste und Ticket - jedes Konto des Teams, nur sichtbare Unternehmen."""
    from core.backend.database import companies

    from .models import TicketRouting
    from .routing import out

    if _portal(request):
        raise HttpError(403, tr("Nur für das Team."))
    found = _scoped(TicketRouting, companies.visible_ids(request.user))
    return {**out(found["shared"]), "companies": {k: out(v) for k, v in found["companies"].items()}}


def _settings_view(request, model, company_id, out):
    from core.backend.database import companies

    company = _sla_company(request, company_id)
    own = model.own(company)
    visible = set(companies.visible_ids(request.user))
    return {**out(own or model.shared()), "company_id": company, "own": own is not None,
            "own_companies": sorted(model.own_companies() & visible),
            "shared_allowed": companies.belongs_to_all(request.user)}


@router.get("/routing/settings")
def get_routing_settings(request, company_id: str = ""):
    from .models import TicketRouting
    from .routing import out

    return _settings_view(request, TicketRouting, company_id, out)


@router.put("/routing")
def put_routing(request, body: dict = Body(...)):
    from .models import TicketRouting
    from .routing import check_assignees, clean, out

    company = _sla_company(request, body.get("company_id"), write=True)
    try:
        cleaned = clean(body)
        check_assignees(cleaned["rules"], company)
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    row = TicketRouting.editable(company)
    row.categories, row.queues, row.rules = cleaned["categories"], cleaned["queues"], cleaned["rules"]
    row.assign = cleaned["assign"]
    row.save()
    return {**out(row), "company_id": company, "own": company is not None}


@router.delete("/routing")
def use_shared_routing(request, company_id: str = ""):
    from .models import TicketRouting
    from .routing import out

    company = _sla_company(request, company_id)
    if company is None:
        raise HttpError(400, tr("Die gemeinsamen Einstellungen lassen sich nicht entfernen."))
    TicketRouting.use_shared(company)
    return {**out(TicketRouting.shared()), "company_id": company, "own": False}


def _templates_out(row) -> dict:
    return {"items": row.items or []}


@router.get("/templates/settings")
def get_template_settings(request, company_id: str = ""):
    from .models import TicketTemplates

    return _settings_view(request, TicketTemplates, company_id, _templates_out)


@router.put("/templates")
def put_templates(request, body: dict = Body(...)):
    from .models import TicketTemplates
    from .templates import clean

    company = _sla_company(request, body.get("company_id"), write=True)
    try:
        items = clean(body.get("items"))
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    row = TicketTemplates.editable(company)
    row.items = items
    row.save()
    return {**_templates_out(row), "company_id": company, "own": company is not None}


@router.delete("/templates")
def use_shared_templates(request, company_id: str = ""):
    from .models import TicketTemplates

    company = _sla_company(request, company_id)
    if company is None:
        raise HttpError(400, tr("Die gemeinsamen Einstellungen lassen sich nicht entfernen."))
    TicketTemplates.use_shared(company)
    return {**_templates_out(TicketTemplates.shared()), "company_id": company, "own": False}


def _portal(request) -> bool:
    from core.backend.platform.portal import is_portal

    return is_portal(request.user)


@router.get("/templates/mine")
def get_personal_templates(request):
    """Die eigenen Textbausteine (Ticket 0.7) - nur die des eigenen Kontos."""
    from .templates import personal

    if _portal(request):
        raise HttpError(403, tr("Nur für das Team."))
    return {"items": personal(request.user)}


@router.put("/templates/mine")
def put_personal_templates(request, body: dict = Body(...)):
    from .templates import save_personal

    if _portal(request):
        raise HttpError(403, tr("Nur für das Team."))
    try:
        return {"items": save_personal(request.user, body.get("items"))}
    except ValueError as error:
        raise HttpError(400, str(error)) from error


@router.get("/{ticket_id}/templates")
def ticket_templates(request, ticket_id: str):
    """
    Die Textbausteine, die fuer dieses Ticket gelten (die seines Unternehmens, dahinter die eigenen) -
    fuer das Antwortfeld; `language` ist die Sprache des Kontakts (Ticket 0.7).
    """
    from .language import ticket_language
    from .templates import for_ticket

    ticket = _ticket_or_404(request, ticket_id)
    return {"items": for_ticket(ticket, request.user), "language": ticket_language(ticket)}


@router.post("/{ticket_id}/templates/{template_id}/render")
def render_template(request, ticket_id: str, template_id: str):
    """Den Text eines Bausteins mit den Werten dieses Tickets, in der Sprache des Kontakts - schreibt nichts."""
    from .language import ticket_language
    from .templates import for_ticket, render, text_for, values_for

    ticket = _ticket_or_404(request, ticket_id)
    found = next((item for item in for_ticket(ticket, request.user) if item.get("id") == template_id), None)
    if found is None:
        raise HttpError(404, tr("Diesen Textbaustein gibt es nicht."))
    language = ticket_language(ticket)
    return {"text": render(text_for(found, language), values_for(ticket, request.user)), "language": language}


# --- Benachrichtigungen (Ticket 0.6) --------------------------------------------------------


@router.get("/notifications")
def get_notify_settings(request):
    """Welche Meldungen das eigene Konto bekommt - nur das eigene."""
    from .notify import settings_of

    return settings_of(request.user)


@router.put("/notifications")
def put_notify_settings(request, body: dict = Body(...)):
    from .notify import save_settings

    if _portal(request):
        raise HttpError(403, tr("Nur für das Team."))
    return save_settings(request.user, body)


# --- Alte Nummern (Ticket 0.6, Zusammenfuehren) ---------------------------------------------


@router.get("/resolve/{value}")
def resolve_ticket(request, value: str):
    """Wohin eine alte Kennung oder Nummer fuehrt - nur zu einem Ticket, das das Konto sieht."""
    from .merge import resolve

    target = resolve(value[:80], visible_tickets(request.user))
    if not target:
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return {"ticket_id": str(_ticket_or_404(request, target).pk)}


#: Zusammenfuehren (Ticket 0.6) - ein eigener Router unter `/tickets/merge`, nur mit Sitzung
#: (`session_only`): endgueltig, also nie mit einem Schluessel oder MCP, immer frisch angemeldet, auf
#: der Demo fuer Demo-Konten zu.
merge_router = Router(auth=django_auth)
#: So oft je Stunde und Konto.
MERGE_LIMIT = 30


def _writable_pair(request, body: dict) -> tuple[Ticket, Ticket]:
    """Quelle und Ziel, wenn das Konto beide sieht und aendern darf, und ihre Organisationen sieht - sonst 404."""
    from core.backend.database.db_api import check_access

    table = TABLES["tickets_tickets"]
    check_access(table, request.user, write=True)
    source_id, target_id = str(body.get("source_id") or ""), str(body.get("target_id") or "")
    try:
        found = {str(t.pk): t for t in base_queryset(table, request.user, write=True).select_related("organization")
                 .filter(pk__in=[source_id, target_id])}
    except (ValueError, ValidationError):
        found = {}
    if source_id not in found or target_id not in found:
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    organizations = {t.organization_id for t in found.values() if t.organization_id}
    if organizations:
        crm = TABLES.get("crm_organizations")
        if crm is None or base_queryset(crm, request.user).filter(pk__in=organizations).count() != len(organizations):
            raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return found[source_id], found[target_id]


@merge_router.post("/preview")
def merge_preview(request, body: dict = Body(...)):
    """Was beim Zusammenfuehren mitzieht, was anhaelt, was Kunden danach lesen - schreibt nichts."""
    from core.backend.database.errors import DataRuleError

    from . import merge

    source, target = _writable_pair(request, body)
    try:
        return merge.plan(source, target, request.user)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@merge_router.post("")
def merge_tickets(request, body: dict = Body(...)):
    """Zusammenfuehren - nur mit `confirm: true`, frisch angemeldet, gebremst; `confirm_portal`, `confirm_loss` eigens."""
    from datetime import timedelta

    from core.backend.accounts import throttle
    from core.backend.accounts.reauth import require_recent_login
    from core.backend.database.errors import DataRuleError

    from . import merge

    if body.get("confirm") is not True:
        raise HttpError(400, tr("Zusammenführen bitte bestätigen."))
    require_recent_login(request)
    source, target = _writable_pair(request, body)
    if throttle.too_often(f"tickets-merge:{request.user.pk}", MERGE_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Zusammenführungen in kurzer Zeit - bitte später noch einmal."))
    try:
        return merge.merge(source.pk, target.pk, request.user, confirm_portal=body.get("confirm_portal") is True,
                           confirm_loss=body.get("confirm_loss") is True)
    except merge.MergeConflict as error:
        raise HttpError(409, str(error)) from error
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


#: Aufteilen (Ticket 0.7) - wie das Zusammenfuehren nur mit Sitzung (`session_only`): nie mit einem
#: Schluessel oder MCP; frisch anmelden muss man sich nicht (nichts geht verloren, nichts nach aussen).
split_router = Router(auth=django_auth)
#: So oft je Stunde und Konto.
SPLIT_LIMIT = 60


def _writable_ticket(request, ticket_id) -> Ticket:
    """Das Ticket, wenn das Konto es sieht und aendern darf und seine Organisation im CRM sieht - sonst 404."""
    from core.backend.database.db_api import check_access

    table = TABLES["tickets_tickets"]
    check_access(table, request.user, write=True)
    try:
        ticket = base_queryset(table, request.user, write=True).filter(pk=str(ticket_id or "")).first()
    except (ValueError, ValidationError):
        ticket = None
    if ticket is None:
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    if ticket.organization_id:
        crm = TABLES.get("crm_organizations")
        if crm is None or not base_queryset(crm, request.user).filter(pk=ticket.organization_id).exists():
            raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return ticket


@split_router.post("/preview")
def split_preview(request, body: dict = Body(...)):
    """Was beim Aufteilen umzieht und was anhaelt - schreibt nichts."""
    from core.backend.database.errors import DataRuleError

    from . import split

    ticket = _writable_ticket(request, body.get("ticket_id"))
    try:
        return split.plan(ticket, body.get("event_ids"))
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@split_router.post("")
def split_ticket(request, body: dict = Body(...)):
    """Die gewaehlten Kommentare in ein neues Ticket - gebremst; `title` fuer das neue Ticket."""
    from datetime import timedelta

    from core.backend.accounts import throttle
    from core.backend.database.errors import DataRuleError

    from . import split

    ticket = _writable_ticket(request, body.get("ticket_id"))
    if throttle.too_often(f"tickets-split:{request.user.pk}", SPLIT_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu oft aufgeteilt in kurzer Zeit - bitte später noch einmal."))
    try:
        with from_request(request):
            return split.split(ticket.pk, body.get("event_ids"), request.user, title=str(body.get("title") or ""),
                               description=str(body.get("description") or ""))
    except split.SplitConflict as error:
        raise HttpError(409, str(error)) from error
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@router.post("/{ticket_id}/comments")
def comment(request, ticket_id: str, body: dict = Body(...)):
    ticket = _ticket_or_404(request, ticket_id)
    try:
        with from_request(request):
            event = add_comment(ticket, request.user, str(body.get("body") or ""), public=body.get("public") is True)
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    return event_out(event)


# --- Anhänge (Ticket 0.4) ------------------------------------------------------------


def _ticket_or_404(request, ticket_id: str) -> Ticket:
    try:
        ticket = visible_tickets(request.user).filter(pk=ticket_id).first()
    except (ValueError, ValidationError):
        ticket = None
    if ticket is None:
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return ticket


def team_url(attachment) -> str:
    return f"/api/tickets/attachments/{attachment.id}"


@router.get("/{ticket_id}/attachments")
def list_attachments(request, ticket_id: str):
    """Alle Anhänge eines Tickets - für das Team, auch die an internen Notizen."""
    from .attachments import attachment_out

    ticket = _ticket_or_404(request, ticket_id)
    return [attachment_out(a, team_url(a)) for a in ticket.attachments.all()]


def _attachment_request_bytes() -> int:
    from .attachments import MAX_REQUEST_BYTES

    return MAX_REQUEST_BYTES


@router.post("/{ticket_id}/attachments")
@upload_limit(lambda request: _attachment_request_bytes())
def upload_attachments(request, ticket_id: str, files: list[UploadedFile] = File(...), event_id: str = Form("")):
    """Dateien an einen Eintrag - ohne `event_id` an das Anlegen des Tickets."""
    from .attachments import AttachmentError, attachment_out, store

    ticket = _ticket_or_404(request, ticket_id)
    events = ticket.events.all()
    event = events.filter(pk=event_id).first() if event_id else events.filter(kind=TicketEvent.CREATED, merged_from="").first()
    if event is None:
        raise HttpError(404, tr("Diesen Eintrag gibt es an diesem Ticket nicht."))
    try:
        with transaction.atomic():
            stored = [store(ticket, event, upload, request.user, source=current_source()) for upload in files]
    except AttachmentError as error:
        raise HttpError(400, str(error)) from error
    return [attachment_out(a, team_url(a)) for a in stored]


@router.get("/attachments/{attachment_id}")
def download_attachment(request, attachment_id: str, download: bool = False):
    from .attachments import serve
    from .models import TicketAttachment

    try:
        attachment = base_queryset(TABLES["tickets_attachments"], request.user).filter(pk=attachment_id).first()
    except (ValueError, ValidationError):
        attachment = None
    if attachment is None:
        raise HttpError(404, tr("Diesen Anhang gibt es nicht."))
    return serve(attachment, download=download)


@router.delete("/attachments/{attachment_id}")
def delete_attachment(request, attachment_id: str):
    """Ein Anhang lässt sich wieder entfernen - von dem, der ihn hochlud, oder einem Admin."""
    try:
        attachment = base_queryset(TABLES["tickets_attachments"], request.user).filter(pk=attachment_id).first()
    except (ValueError, ValidationError):
        attachment = None
    if attachment is None:
        raise HttpError(404, tr("Diesen Anhang gibt es nicht."))
    if not (request.user.is_staff or attachment.user_id == request.user.pk):
        raise HttpError(403, tr("Nur wer ihn hochgeladen hat, darf ihn entfernen."))
    attachment.delete()
    return {"ok": True}

