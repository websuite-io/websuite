"""
Die Wege der Zufriedenheit (`tickets.zufriedenheit`).

- **Link aus der Mail** (`/api/tickets-zufriedenheit/link…`, ohne Anmeldung, in `ANONYMOUS`): das
  Geheimnis im Rumpf, nie in der Adresse; CSRF wie die Anmeldung; gebremst je Adresse; eine unbekannte,
  verbrauchte oder abgelaufene Frage antwortet gleich („gilt nicht mehr“). Heraus gehen nur Nummer,
  Betreff und Stand - kein Verlauf, keine Namen.
- **Portal** (`/api/tickets-zufriedenheit/portal/…`): wie jeder Weg des Portals mit `portal_scope` - nur
  Anliegen der eigenen Organisation, die der Zugang sieht, bewerten nur mit Schreibrecht, nie in der
  Kundenansicht des Teams; nur erledigte Anliegen.
- **Team:** liest die Bewertungen ueber `/api/db` (`tickets_zufriedenheit_ratings`, je Unternehmen wie
  das Ticket) - schreiben kann sie niemand.
"""

from datetime import timedelta

from django.core.exceptions import ValidationError
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts import throttle
from core.backend.i18n import tr

from . import ratings
from .models import TicketRating

link_router = Router(auth=None)
portal_router = Router(auth=django_auth)

#: So oft je Stunde und Adresse - pruefen und bewerten zusammen.
LINK_LIMIT = 30
PORTAL_SEES = ("crm", "tickets")


def _client(request) -> str:
    return throttle.client_ip(request) or "?"


def _brake(request) -> None:
    if throttle.too_often(ratings.throttle_key("tickets-rating-link", _client(request)), LINK_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Versuche - bitte später noch einmal."))


def _link_out(rating: TicketRating | None) -> dict:
    from modules.tickets.public import Ticket

    state = ratings.state_of(rating)
    if state != "open":
        return {"state": "invalid" if state != "rated" else "rated"}
    ticket = Ticket.objects.filter(pk=rating.ticket_id).first()
    return {"state": "open", "number": ticket.display_id, "title": ticket.title}


@link_router.post("/link/check")
def check_link(request, body: dict = Body(...)):
    """Gilt der Link? Nur Nummer und Betreff - sonst nichts."""
    _brake(request)
    return _link_out(ratings.by_secret(str(body.get("token") or "")))


@link_router.post("/link")
def rate_by_link(request, body: dict = Body(...)):
    _brake(request)
    rating = ratings.by_secret(str(body.get("token") or ""))
    if ratings.state_of(rating) != "open":
        raise HttpError(400, tr("Der Link gilt nicht mehr."))
    try:
        ratings.submit(rating.pk, body.get("score"), body.get("comment"), via=TicketRating.MAIL)
    except ratings.RatingError as error:
        raise HttpError(400, str(error)) from error
    return {"state": "rated"}


def _portal_ticket(request, ticket_id: str, *, write: bool = False) -> dict:
    """Das Anliegen, wenn dieser Zugang es sieht (wie jeder Weg des Portals) - sonst 404."""
    from modules.kundenportal.public import portal_scope
    from modules.tickets.public import TicketNotFound, customer_ticket

    scope = portal_scope(request, preview_modules=PORTAL_SEES)
    if write:
        scope.require_write()
    scope.require_ticket(ticket_id)
    try:
        return customer_ticket(scope.organization_id, ticket_id, scope.company_id)
    except (TicketNotFound, ValidationError, ValueError) as error:
        raise HttpError(404, tr("Dieses Anliegen gibt es nicht.")) from error


def _portal_out(ticket: dict, rating: TicketRating | None) -> dict:
    if ticket["status"] != "done":
        return {"state": "not_done"}
    if rating is not None and rating.rated_at is not None:
        return {"state": "rated", "score": rating.score, "comment": rating.comment}
    return {"state": "open"}


@portal_router.get("/tickets/{ticket_id}")
def portal_rating(request, ticket_id: str):
    ticket = _portal_ticket(request, ticket_id)
    return _portal_out(ticket, TicketRating.objects.filter(ticket_id=ticket["id"]).first())


@portal_router.post("/tickets/{ticket_id}")
def portal_rate(request, ticket_id: str, body: dict = Body(...)):
    ticket = _portal_ticket(request, ticket_id, write=True)
    if ticket["status"] != "done":
        raise HttpError(400, tr("Bewerten lässt sich ein erledigtes Anliegen."))
    rating = ratings.for_portal(ticket["id"])
    try:
        rating = ratings.submit(rating.pk, body.get("score"), body.get("comment"), via=TicketRating.PORTAL,
                                user=request.user)
    except ratings.RatingError as error:
        raise HttpError(400, str(error)) from error
    return _portal_out(ticket, rating)
