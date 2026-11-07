"""
`/api/tickets-ki` - der Entwurf der KI am Ticket, fuer das Team (KI 0.3). Nur mit Sitzung.

Wer die Tickets sehen darf (`is_allowed`, wie die Seite des Teams), sieht den Entwurf eines Tickets,
das er auch sonst saehe (Unternehmen, wie `/api/db`); ein unbekanntes oder fremdes Ticket ist 404. „Uebernehmen“ gibt den Text zurueck - in das Antwortfeld, das
Team schickt selbst ab; „Verwerfen“ legt ihn weg. Die Einstellung „automatisch“ stellen Admins.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.registry.access import is_allowed
from core.backend.platform.portal import is_portal
from modules.tickets.public import team_ticket

from . import drafts
from .models import SuggestedReply, TicketsKiSettings

router = Router(auth=django_auth)


def _ticket(request, ticket_id: str) -> str:
    """Nur fuer das Team mit Recht auf die Tickets und nur ein Ticket, das das Konto sieht (Unternehmen)."""
    if is_portal(request.user) or not is_allowed(request.user, "tickets") \
            or team_ticket(ticket_id, user=request.user) is None:
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return ticket_id


@router.get("/drafts/{ticket_id}")
def draft(request, ticket_id: str):
    return drafts.out(drafts.current(_ticket(request, ticket_id)))


@router.post("/drafts/{ticket_id}/accept")
def accept(request, ticket_id: str):
    """Den Entwurf uebernehmen - er kommt ins Antwortfeld, gesendet wird dort."""
    reply = drafts.current(_ticket(request, ticket_id))
    if reply is None or reply.status != SuggestedReply.DRAFT:
        raise HttpError(404, tr("Dafür gibt es keinen Vorschlag."))
    drafts.settle(reply, SuggestedReply.ACCEPTED)
    return {"text": reply.text}


@router.post("/drafts/{ticket_id}/discard")
def discard(request, ticket_id: str):
    reply = drafts.current(_ticket(request, ticket_id))
    if reply is None:
        raise HttpError(404, tr("Dafür gibt es keinen Vorschlag."))
    drafts.settle(reply, SuggestedReply.DISCARDED)
    return {"ok": True}


# --- Einstellungen (nur Administratoren) ----------------------------------------


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Nur Administratoren dürfen das."))


def _settings_out(settings: TicketsKiSettings) -> dict:
    return {"auto_suggest": settings.auto_suggest}


def _company(request, value, *, write: bool = False):
    """Fuer alle (leer) oder ein Unternehmen, das das Konto sieht - wie die Einstellungen der Tickets."""
    from core.backend.database import companies

    _require_admin(request)
    return companies.settings_company(request.user, value, write=write)


@router.get("/settings")
def get_settings(request, company_id: str = ""):
    """
    Die Einstellung fuer alle (`company_id` leer) oder ein Unternehmen (Ticket 0.7) - `own` sagt, ob es
    eine eigene hat (sonst steht hier die gemeinsame, die fuer es gilt).
    """
    from core.backend.database import companies

    company = _company(request, company_id)
    own = TicketsKiSettings.own(company)
    visible = set(companies.visible_ids(request.user))
    return {**_settings_out(own or TicketsKiSettings.shared()), "company_id": company, "own": own is not None,
            "own_companies": sorted(TicketsKiSettings.own_companies() & visible),
            "shared_allowed": companies.belongs_to_all(request.user)}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    company = _company(request, body.get("company_id"), write=True)
    if "auto_suggest" in body and not isinstance(body["auto_suggest"], bool):
        raise HttpError(400, tr("„auto_suggest“ muss wahr oder falsch sein."))
    settings = TicketsKiSettings.editable(company)
    if "auto_suggest" in body:
        settings.auto_suggest = body["auto_suggest"]
    settings.save()
    return {**_settings_out(settings), "company_id": company, "own": company is not None}


@router.delete("/settings")
def use_shared_settings(request, company_id: str = ""):
    """Ein Unternehmen nimmt wieder die Einstellung fuer alle."""
    company = _company(request, company_id)
    if company is None:
        raise HttpError(400, tr("Die gemeinsame Einstellung lässt sich nicht entfernen."))
    TicketsKiSettings.use_shared(company)
    return {**_settings_out(TicketsKiSettings.shared()), "company_id": company, "own": False}
