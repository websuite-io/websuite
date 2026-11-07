"""
Ticket → Mail: eine Antwort an den Kunden geht aus dem Postfach des Tickets hinaus.

Nur fuer Tickets aus einer Mail (`external_source == "mail"`) und nur fuer oeffentliche Kommentare
des Teams, die hier entstanden (kein `source`, nicht vom Kunden) - Eingespieltes geht nie zurueck.
**Nur aus der Oberflaeche:** ein Kommentar per API-Schluessel oder MCP geht nicht hinaus (der Ausgang
sagt „abgelehnt“) - Mails nach aussen loest nur ein Mensch in einer Sitzung aus.
**Empfaenger** ist der beim Anlegen festgehaltene (`MailTicket.recipient`), nie „wer zuletzt schrieb“;
die Antwort haengt sich in die Unterhaltung der letzten zugeordneten Mail, mit der Nummer des Tickets
im Betreff.

**Dieselbe Pruefung wie in Mail:** wer schreibt, braucht das Recht „Mails senden“ und muss das
Postfach lesen duerfen - sonst bleibt die Antwort im Ticket und der Ausgang sagt „abgelehnt“.
Gesendet wird nach dem Commit; scheitert es (Server, Bremse, Demo), versucht es der Zeitplan
`tickets.mail.send` bis zu `Outbox.MAX_ATTEMPTS` Mal.
"""

from __future__ import annotations

import logging

from django.contrib.auth import get_user_model
from django.db import transaction

from core.backend.i18n import tr
from modules.mail.public import MailError, can_reply, link_message, linked_messages, send_reply
from modules.tickets.public import Ticket, TicketEvent, set_event_external, written_in_session

from .inbound import SOURCE, TARGET, tag_for
from .models import MailTicket, Outbox

log = logging.getLogger(__name__)


def on_event(sender, ticket, event, **kwargs) -> None:
    if event.kind != TicketEvent.COMMENT or not event.public or event.source or event.from_customer:
        return
    if ticket.external_source != SOURCE or not (event.body or "").strip():
        return
    if not written_in_session():
        Outbox.objects.get_or_create(event_id=str(event.pk), defaults={
            "ticket_id": str(ticket.pk), "state": Outbox.REFUSED,
            "error": tr("Per Mail antwortet nur, wer in der Oberfläche schreibt - nicht per API-Schlüssel oder MCP.")})
        return
    item, created = Outbox.objects.get_or_create(event_id=str(event.pk), defaults={"ticket_id": str(ticket.pk)})
    if created:
        transaction.on_commit(lambda: deliver(item.pk))


def _recipient(ticket_id) -> str:
    return MailTicket.objects.filter(ticket_id=str(ticket_id)).values_list("recipient", flat=True).first() or ""


def _latest_inbound(ticket_id) -> dict | None:
    """Die letzte zugeordnete Mail (nach Abholzeit) - nur fuer den Thread, nie fuer den Empfaenger."""
    inbound = [m for m in linked_messages(TARGET, ticket_id) if m["direction"] == "in" and not m["automatic"]]
    return inbound[-1] if inbound else None


def deliver(outbox_id) -> str:
    item = Outbox.objects.filter(pk=outbox_id).first()
    if item is None or item.state in (Outbox.SENT, Outbox.REFUSED):
        return ""
    event = TicketEvent.objects.filter(pk=item.event_id).select_related("user").first()
    ticket = Ticket.objects.filter(pk=item.ticket_id).first()
    original = _latest_inbound(item.ticket_id) if ticket else None
    recipient = _recipient(item.ticket_id)
    if event is None or ticket is None or original is None or not recipient:
        return _finish(item, Outbox.REFUSED, tr("Zu diesem Ticket gibt es keine Mail, auf die man antworten könnte."))
    user = event.user
    if user is not None:
        user = get_user_model().objects.filter(pk=user.pk).first()
    if user is None or not can_reply(user, original["id"]):
        return _finish(item, Outbox.REFUSED, tr("Ohne das Recht „Mails senden“ bleibt die Antwort im Ticket."))
    try:
        sent = send_reply(original["id"], event.body, user=user, tag=tag_for(ticket.display_id), to=[recipient])
    except MailError as error:
        item.attempts += 1
        state = Outbox.FAILED if item.attempts >= Outbox.MAX_ATTEMPTS else Outbox.PENDING
        return _finish(item, state, str(error))
    except Exception:  # noqa: BLE001 - ein Fehler beim Senden haelt das Ticket nicht auf
        log.exception("Antwort aus Ticket %s", item.ticket_id)
        item.attempts += 1
        return _finish(item, Outbox.FAILED if item.attempts >= Outbox.MAX_ATTEMPTS else Outbox.PENDING,
                       tr("Senden gescheitert."))
    link_message(sent["id"], TARGET, ticket.pk, label=ticket.display_id, auto=True)
    set_event_external(event.pk, f"mail:{sent['id']}")
    item.message_id = sent["id"]
    return _finish(item, Outbox.SENT, "")


def _finish(item: Outbox, state: str, error: str) -> str:
    item.state, item.error = state, error[:300]
    item.save()
    return state


def interval() -> int:
    """Alle 5 Minuten, solange etwas wartet - sonst nie."""
    try:
        return 5 if Outbox.objects.filter(state=Outbox.PENDING).exists() else 0
    except Exception:  # Tabelle noch nicht angelegt
        return 0


def retry() -> str:
    states = [deliver(item.pk) for item in Outbox.objects.filter(state=Outbox.PENDING)[:50]]
    return tr("{sent} gesendet, {pending} warten.", sent=states.count(Outbox.SENT), pending=states.count(Outbox.PENDING))


def status(ticket_id) -> dict:
    """Fuer die Seite des Tickets: geht es per Mail, an wen, und wie stand die letzte Antwort?"""
    ticket = Ticket.objects.filter(pk=ticket_id).first()
    if ticket is None or ticket.external_source != SOURCE:
        return {"mail": False}
    last = Outbox.objects.filter(ticket_id=str(ticket.pk)).order_by("-created_at").first()
    return {
        "mail": True, "to": _recipient(ticket.pk),
        "last": {"state": last.state, "error": last.error, "at": last.updated_at.isoformat()} if last else None,
    }
