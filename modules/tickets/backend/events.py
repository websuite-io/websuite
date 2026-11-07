"""
`ticket_event_created` - ein neuer Eintrag im Verlauf, für andere Module.

Die Tickets wissen nichts vom Kunden-Portal; das Portal hört hierauf und schickt Mails.
Gesendet für jeden neuen Eintrag (angelegt, Kommentar, Statuswechsel, Änderung), nicht beim
Einlesen einer Sicherung. Argumente: `ticket`, `event`. Erreichbar über `modules/tickets/public/`.
"""

from django.db.models.signals import post_save
from django.dispatch import Signal, receiver

from .models import TicketAttachment, TicketEvent

ticket_event_created = Signal()

#: Ein Anhang ist dazugekommen - nur, wenn er hier entstand (nicht eingespielt, `source` leer).
#: Argumente: `ticket`, `attachment`. Erweiterungen wie der Helpdesk schicken ihn hinüber.
attachment_created = Signal()

#: Ein Kunde oeffnet seine Tickets im Portal (`customer_tickets`) - Argument `organization_id`.
#: Eine Erweiterung, die Tickets aus einem anderen System holt, kann dann frisch abgleichen.
customer_tickets_requested = Signal()


@receiver(post_save, sender=TicketEvent)
def announce(sender, instance, created, raw=False, **kwargs):
    if created and not raw:
        from .sla import mark_response

        mark_response(instance)
        if instance.kind == TicketEvent.COMMENT and instance.from_customer:
            from .notify import customer_reply

            customer_reply(instance.ticket)
        ticket_event_created.send(sender=TicketEvent, ticket=instance.ticket, event=instance)


@receiver(post_save, sender=TicketAttachment)
def announce_attachment(sender, instance, created, raw=False, **kwargs):
    if created and not raw and not instance.source:
        attachment_created.send(sender=TicketAttachment, ticket=instance.ticket, attachment=instance)

