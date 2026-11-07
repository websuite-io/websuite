"""
Der Verlauf eines Tickets schreibt sich selbst - wie die Chronik im CRM.

- Neu angelegt -> `created`.
- Status -> `status_change` mit `status_from`/`status_to`.
- Andere beobachtete Felder -> `change` mit `{feld: [vorher, nachher]}`.

Autor ist, wer gerade schreibt (`current_actor`, gesetzt von `/api/db` und MCP) - sonst
der, der das Ticket angelegt hat. Beim Einlesen einer Sicherung (`raw`) läuft nichts;
der Verlauf kommt dann aus der Datei.
"""

from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from core.backend.database.actor import current_actor
from core.backend.platform.portal import is_portal

from .models import Ticket, TicketEvent
from .sources import current_source

WATCHED = ("title", "priority", "organization_id", "contact_id", "assigned_to_id", "category", "queue")


def _author(instance):
    actor = current_actor()
    if actor is not None and getattr(actor, "is_authenticated", False):
        return actor
    return instance.user


def _value(value):
    return "" if value is None else str(value)


@receiver(pre_save, sender=Ticket)
def remember_before(sender, instance, raw=False, **kwargs):
    instance._tickets_before = None
    if raw or instance._state.adding:
        return
    instance._tickets_before = Ticket.objects.filter(pk=instance.pk).values("status", *WATCHED).first()


@receiver(post_save, sender=Ticket)
def write_history(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    author = _author(instance)
    from . import notify
    from .sla import store_due

    if created:
        TicketEvent.objects.create(ticket=instance, user=author, kind=TicketEvent.CREATED, from_customer=is_portal(author),
                                   source=current_source())
        store_due(instance)
        if instance.assigned_to_id:
            notify.assigned(instance, author)
        return
    before = getattr(instance, "_tickets_before", None)
    if not before:
        return
    if before["priority"] != instance.priority:
        store_due(instance)
    if instance.assigned_to_id and before["assigned_to_id"] != instance.assigned_to_id:
        notify.assigned(instance, author)
    if before["status"] != instance.status:
        TicketEvent.objects.create(
            ticket=instance, user=author, kind=TicketEvent.STATUS_CHANGE,
            status_from=before["status"], status_to=instance.status, from_customer=is_portal(author),
            source=current_source(),
        )
    changes = {}
    for field in WATCHED:
        old, new = _value(before.get(field)), _value(getattr(instance, field))
        if old != new:
            changes[field] = [old, new]
    if changes:
        TicketEvent.objects.create(ticket=instance, user=author, kind=TicketEvent.CHANGE, changes=changes,
                                   source=current_source())
