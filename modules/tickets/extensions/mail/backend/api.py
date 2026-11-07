"""`/api/tickets/mail` - Postfaecher fuer Tickets (Administratoren) und der Mail-Stand eines Tickets."""

import uuid

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from modules.mail.public import mailboxes
from modules.tickets.public import visible_tickets

KEY = __import__("re").compile(r"^[a-z0-9][a-z0-9_-]{0,59}$")

from . import outbound
from .models import TicketMailbox

router = Router(auth=django_auth)


def _admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das stellt nur ein Administrator ein."))


@router.get("/settings")
def get_settings(request):
    _admin(request)
    chosen = dict(TicketMailbox.objects.values_list("mailbox_id", "category"))
    return {"mailboxes": [{**box, "tickets": box["id"] in chosen, "category": chosen.get(box["id"], "")}
                          for box in mailboxes()]}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    _admin(request)
    wanted = body.get("mailbox_ids")
    if not isinstance(wanted, list):
        raise HttpError(400, tr("'mailbox_ids' ist eine Liste."))
    categories = body.get("categories") or {}
    if not isinstance(categories, dict):
        raise HttpError(400, tr("'categories' ist eine Zuordnung Postfach → Kategorie."))
    known = {box["id"] for box in mailboxes()}
    wanted = {str(w) for w in wanted if str(w) in known}
    TicketMailbox.objects.exclude(mailbox_id__in=wanted).delete()
    for mailbox_id in wanted:
        category = str(categories.get(mailbox_id) or "").strip().lower()
        if category and not KEY.match(category):
            raise HttpError(400, tr("Diese Kategorie gibt es nicht."))
        TicketMailbox.objects.update_or_create(mailbox_id=mailbox_id, defaults={"category": category})
    return get_settings(request)


@router.get("/tickets/{ticket_id}")
def ticket_status(request, ticket_id: uuid.UUID):
    """Geht eine Antwort an den Kunden als Mail - an wen, und wie stand die letzte?"""
    if not visible_tickets(request.user).filter(pk=ticket_id).exists():
        raise HttpError(404, tr("Dieses Ticket gibt es nicht."))
    return outbound.status(ticket_id)
