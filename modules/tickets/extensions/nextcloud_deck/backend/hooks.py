"""
Wo die Erweiterung zuhoert: neue Eintraege im Verlauf (→ Warteschlange nach Deck) und ein Kunde,
der seine Tickets oeffnet (→ frisch abgleichen, hoechstens einmal je Minute).
"""

import logging

from core.backend.registry.state import is_enabled

from .models import SOURCE, CardRef, DeckSettings, Outbox

log = logging.getLogger(__name__)
MODULE = "tickets.nextcloud_deck"
#: So alt darf der letzte Abgleich sein, wenn ein Kunde seine Tickets oeffnet.
FRESH_SECONDS = 60


def _settings_for(ticket) -> DeckSettings | None:
    """
    Die Konfiguration des Unternehmens dieses Tickets (Core 1.3.5, Stufe 6) - `None`, wenn die
    Erweiterung aus ist oder das Unternehmen kein eingerichtetes Board hat. Ein Ticket geht nur
    auf das Board seines Unternehmens.
    """
    if not is_enabled(MODULE):
        return None
    settings = DeckSettings.objects.filter(company_id=ticket.company_id).first()
    return settings if settings is not None and settings.ready else None


def on_ticket_event(sender, ticket, event, **kwargs):
    """Was in der WebSuite entsteht, geht nach Deck - Eingespieltes (mit `source`) nie zurueck."""
    if event.source or not ticket.organization_id:
        return
    settings = _settings_for(ticket)
    if settings is None:
        return
    from . import sync

    backed = (ticket.external_source == SOURCE and ticket.external_id) or CardRef.objects.filter(ticket_id=ticket.pk).exists()
    pending = Outbox.objects.filter(ticket_id=ticket.pk, kind=Outbox.CREATE_CARD).exists()
    if event.kind == "created" and not backed:
        sync.enqueue(Outbox.CREATE_CARD, ticket.pk, settings=settings)
    elif event.kind == "comment" and event.public and (backed or pending):
        sync.enqueue(Outbox.COMMENT, ticket.pk, event.pk, settings=settings)
    elif event.kind == "status_change" and (backed or pending):
        sync.enqueue(Outbox.MOVE, ticket.pk, settings=settings)
    elif event.kind == "cancelled" and (backed or pending):
        sync.enqueue(Outbox.CANCEL, ticket.pk, settings=settings)


def on_attachment(sender, ticket, attachment, **kwargs):
    """
    Eine Datei an einem oeffentlichen Eintrag (neues Anliegen, Antwort an den Kunden oder von ihm),
    die hier entstand, geht in den Ordner des Kunden und an die Karte (Deck 0.2). Eingespielte
    Anhaenge (`source`) meldet die Tickets gar nicht erst; an einer internen Notiz bleibt sie hier.
    """
    if attachment.source or not ticket.organization_id:
        return
    settings = _settings_for(ticket)
    if settings is None:
        return
    event = attachment.event
    if not (event.kind == "created" or (event.kind == "comment" and event.public)):
        return
    backed = (ticket.external_source == SOURCE and ticket.external_id) or CardRef.objects.filter(ticket_id=ticket.pk).exists()
    pending = Outbox.objects.filter(ticket_id=ticket.pk, kind=Outbox.CREATE_CARD).exists()
    if not (backed or pending):
        return
    from . import sync

    sync.enqueue(Outbox.ATTACHMENT, ticket.pk, event.pk, settings=settings, attachment_id=attachment.pk)


def on_customer_read(sender, organization_id, **kwargs):
    """Ein Kunde oeffnet seine Tickets: ist ein Abgleich aelter als eine Minute, jetzt (alle bereiten)."""
    if not is_enabled(MODULE):
        return
    from core.backend.platform import schedules

    from . import sync

    ages = [sync.last_sync_age(settings) for settings in DeckSettings.ready_ones()]
    if not ages or all(age is not None and age < FRESH_SECONDS for age in ages):
        return
    schedule = schedules.find("tickets.nextcloud_deck.sync")
    if schedule is not None:
        schedules.run(schedule, by="portal")  # mit Sperre; laeuft er schon, wird nicht gewartet


def connection_in_use(connection) -> list[str]:
    return ["tickets.nextcloud_deck.connection.usedBy"] if DeckSettings.objects.filter(connection_id=str(connection.id)).exists() else []


def merge_check(sender, source, target, **kwargs) -> list[dict]:
    """Ein Ticket mit Karte in Deck geht nicht in ein anderes (Ticket 0.6) - die Karte bliebe ohne Ticket."""
    from core.backend.i18n import tr

    from .models import CardRef

    if CardRef.objects.filter(ticket_id=source.pk).exists():
        return [{"blocked": tr("{number} hat eine Karte in Nextcloud Deck - dort erledigen statt zusammenführen.",
                               number=source.display_id)}]
    return []
