"""
Wo die Erweiterung zuhoert: neue Eintraege im Verlauf (→ Warteschlange in den Helpdesk) und ein
Kunde, der seine Tickets oeffnet (→ frisch abgleichen, hoechstens einmal je Minute).
"""

import logging

from core.backend.registry.state import is_enabled

from .models import SOURCE, HelpdeskSettings, Outbox

log = logging.getLogger(__name__)
MODULE = "tickets.helpdesk"
#: So alt darf der letzte Abgleich sein, wenn ein Kunde seine Tickets oeffnet.
FRESH_SECONDS = 60


def _settings_for(ticket) -> HelpdeskSettings | None:
    """
    Die Konfiguration des Unternehmens dieses Tickets (Core 1.3.5, Stufe 6) - `None`, wenn die
    Erweiterung aus ist oder das Unternehmen keinen eingerichteten Helpdesk hat. Ein Ticket geht nur in
    den Helpdesk seines Unternehmens.
    """
    if not is_enabled(MODULE):
        return None
    settings = HelpdeskSettings.objects.filter(company_id=ticket.company_id).first()
    return settings if settings is not None and settings.ready else None


def on_ticket_event(sender, ticket, event, **kwargs):
    """Was in der WebSuite entsteht, geht in den Helpdesk - Eingespieltes (mit `source`) nie zurueck."""
    if event.source or not ticket.organization_id:
        return
    settings = _settings_for(ticket)
    if settings is None:
        return
    from . import sync

    linked = ticket.external_source == SOURCE and bool(ticket.external_id)
    if ticket.external_source and not linked:
        return  # gehoert einem anderen System (etwa Nextcloud Deck)
    pending = Outbox.objects.filter(ticket_id=ticket.pk, kind=Outbox.CREATE_TICKET).exists()
    if event.kind == "created" and not linked:
        sync.enqueue(Outbox.CREATE_TICKET, ticket.pk, settings=settings)
    elif event.kind == "comment" and event.public and (linked or pending):
        sync.enqueue(Outbox.REPLY, ticket.pk, event.pk, settings=settings)
    elif event.kind == "status_change" and (linked or pending):
        if event.status_to == "done" and _follows_cancel(ticket, event):
            return  # das Stornieren hat den Status im Helpdesk schon gesetzt („Closed“)
        sync.enqueue(Outbox.STATUS, ticket.pk, settings=settings)
    elif event.kind == "cancelled" and (linked or pending):
        sync.enqueue(Outbox.CANCEL, ticket.pk, settings=settings)


def on_attachment(sender, ticket, attachment, **kwargs):
    """Ein Anhang, der hier entstand, geht in den Helpdesk - an seine Nachricht oder ans Ticket."""
    if not ticket.organization_id:
        return
    settings = _settings_for(ticket)
    if settings is None:
        return
    linked = ticket.external_source == SOURCE and bool(ticket.external_id)
    pending = Outbox.objects.filter(ticket_id=ticket.pk, kind=Outbox.CREATE_TICKET).exists()
    if not (linked or pending):
        return
    if not attachment.event.public and not attachment.event.kind == "created":
        return  # an einer internen Notiz: bleibt hier
    from . import sync

    sync.enqueue(Outbox.ATTACH, ticket.pk, attachment.pk, settings=settings)


def _follows_cancel(ticket, event) -> bool:
    """Ist dieser Statuswechsel die Folge eines Stornierens (der Eintrag direkt davor)?"""
    before = ticket.events.exclude(pk=event.pk).order_by("-created_at").values_list("kind", flat=True).first()
    return before == "cancelled"


def on_customer_read(sender, organization_id, **kwargs):
    """Ein Kunde oeffnet seine Tickets: ist ein Abgleich aelter als eine Minute, jetzt (alle bereiten)."""
    if not is_enabled(MODULE):
        return
    from core.backend.platform import schedules

    from . import sync

    ages = [sync.last_sync_age(settings) for settings in HelpdeskSettings.ready_ones()]
    if not ages or all(age is not None and age < FRESH_SECONDS for age in ages):
        return
    schedule = schedules.find("tickets.helpdesk.sync")
    if schedule is not None:
        schedules.run(schedule, by="portal")  # mit Sperre; laeuft er schon, wird nicht gewartet


def connection_in_use(connection) -> list[str]:
    in_use = HelpdeskSettings.objects.filter(connection_id=str(connection.id)).exists()
    return ["tickets.helpdesk.connection.usedBy"] if in_use else []


def merge_check(sender, source, target, **kwargs) -> list[dict]:
    """
    Ein Ticket, das noch auf dem Weg in den Helpdesk ist, geht nicht in ein anderes (Ticket 0.6) - der
    Ausgang zeigte danach auf ein geloeschtes Ticket. Angekommene tragen ihre Herkunft und halten
    ohnehin an.
    """
    from core.backend.i18n import tr

    if Outbox.objects.filter(ticket_id=source.pk).exists():
        return [{"blocked": tr("{number} wartet noch auf den Abgleich mit dem Helpdesk - danach dort zusammenführen.",
                               number=source.display_id)}]
    return []
