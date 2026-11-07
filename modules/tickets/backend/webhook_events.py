"""
Die Ereignisse der Tickets fuer andere Programme - als Webhook ueber den Core (`platform/events.py`).

Sie folgen dem Verlauf (`TicketEvent`): jeder neue Eintrag „angelegt“, „Kommentar“ oder
„Statuswechsel“ wird ein Ereignis; „Status erledigt“ zusaetzlich `tickets.ticket.closed`.
Auch Eintraege aus Deck oder Helpdesk - ein dort angelegtes Ticket ist ebenso neu; woher es
kommt, steht in `source`. Nicht beim Einlesen einer Sicherung.
"""

from django.db.models.signals import post_save
from django.dispatch import receiver

from core.backend.platform.events import emit
from core.backend.registry import register_event

from .models import Ticket, TicketEvent

TICKET = {"id": "9", "number": "T9", "title": "Login geht nicht", "status": "open", "priority": "normal",
          "organization_id": "12", "organization_name": "Muster GmbH", "contact_id": "34", "assigned_to": "",
          "source": "", "from_customer": True, "company_id": "7"}


def register() -> None:
    register_event("tickets.ticket.created", label="tickets.events.created", module="tickets", example=TICKET)
    register_event("tickets.ticket.commented", label="tickets.events.commented", module="tickets",
                   example={**TICKET, "comment": "Danke, geht wieder.", "public": True})
    register_event("tickets.ticket.status_changed", label="tickets.events.statusChanged", module="tickets",
                   example={**TICKET, "status": "in_progress", "status_from": "open", "status_to": "in_progress"})
    register_event("tickets.ticket.closed", label="tickets.events.closed", module="tickets",
                   example={**TICKET, "status": "done", "status_from": "in_progress", "status_to": "done"})
    register_event("tickets.ticket.sla_breached", label="tickets.events.slaBreached", module="tickets",
                   example={"id": "9", "number": "T9", "title": "Login geht nicht", "status": "open",
                            "priority": "high", "kind": "response", "due": "2026-10-22T10:00:00+00:00",
                            "organization_id": "12", "organization_name": "Muster GmbH"})


def ticket_data(ticket: Ticket, event: TicketEvent) -> dict:
    return {"id": str(ticket.pk), "number": ticket.display_id, "title": ticket.title, "status": ticket.status,
            "priority": ticket.priority, "organization_id": str(ticket.organization_id or ""),
            "organization_name": ticket.organization.name if ticket.organization_id else "",
            "contact_id": str(ticket.contact_id or ""),
            "assigned_to": ticket.assigned_to.get_username() if ticket.assigned_to_id else "",
            "source": event.source, "from_customer": event.from_customer,
            # Je Unternehmen (Core 1.3.5): wem das Ticket gehoert - fuer Filter in Automationen und KPI.
            "company_id": str(ticket.company_id)}


@receiver(post_save, sender=TicketEvent, dispatch_uid="tickets_webhook_event")
def announce(sender, instance, created, raw=False, **kwargs):
    if not created or raw:
        return
    data = ticket_data(instance.ticket, instance)
    if instance.kind == TicketEvent.CREATED:
        emit("tickets.ticket.created", data)
    elif instance.kind == TicketEvent.COMMENT:
        emit("tickets.ticket.commented", {**data, "comment": instance.body, "public": instance.public})
    elif instance.kind == TicketEvent.STATUS_CHANGE:
        changed = {**data, "status_from": instance.status_from, "status_to": instance.status_to}
        emit("tickets.ticket.status_changed", changed)
        if instance.status_to == Ticket.DONE:
            emit("tickets.ticket.closed", changed)
