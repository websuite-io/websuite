from django.apps import AppConfig


class NextcloudDeckConfig(AppConfig):
    """
    Nextcloud Deck - eine Erweiterung der Tickets: Deck ist die Quelle.

    Das Label ist `tickets_nextcloud_deck` (`<modul>_<name>`): daran haengen Tabellen und
    Migrationen. Router, Zeitplan und Signale gelten nur, solange sie und die Tickets
    eingeschaltet sind (`module="tickets.nextcloud_deck"`).
    """

    name = "modules.tickets.extensions.nextcloud_deck.backend"
    label = "tickets_nextcloud_deck"
    verbose_name = "Tickets: Nextcloud Deck"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            connect_receiver,
            register_connection_kind,
            register_router,
            register_schedule,
        )
        from modules.tickets.public import attachment_created, customer_tickets_requested, ticket_event_created

        from . import hooks, sync
        from .api import router
        from .deck import test_connection
        from .models import DeckSettings, Outbox

        module = "tickets.nextcloud_deck"
        # Einstellungen mit dem Zugang einer Verbindung - nur mit Sitzung, nie mit einem API-Schluessel.
        register_router("/tickets/deck", router, module=module, session_only=True)
        # Die Nextcloud als Verbindung (Einstellungen → Verbindungen) - spaeter auch fuer Talk.
        register_connection_kind(
            ConnectionKind(
                kind="nextcloud",
                label="tickets.nextcloud_deck.connection.nextcloud",
                fields=(
                    {"name": "url", "label": "tickets.nextcloud_deck.connection.url", "type": "url"},
                    {"name": "username", "label": "tickets.nextcloud_deck.connection.username", "type": "text"},
                    {"name": "secret", "label": "tickets.nextcloud_deck.connection.password", "type": "secret",
                     "open": {"path": "/settings/user/security", "label": "tickets.nextcloud_deck.connection.password.open"}},
                ),
                test=test_connection,
                in_use=hooks.connection_in_use,
            ),
            module=module,
        )

        def interval() -> int:
            """Der kleinste Abstand der bereiten Konfigurationen (je Unternehmen eine) - ohne: nie."""
            try:
                minutes = [s.interval_minutes for s in DeckSettings.ready_ones()]
            except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
                return 0
            return min(minutes) if minutes else 0

        register_schedule("tickets.nextcloud_deck.sync", label="tickets.nextcloud_deck.schedule", every=interval,
                          job=sync.run, module=module)

        def attachments_due() -> int:
            """Jede Minute, solange ein Anhang wartet - sonst nicht (Deck 0.2)."""
            try:
                ready = [s.pk for s in DeckSettings.ready_ones()]
                waiting = bool(ready) and Outbox.objects.filter(kind=Outbox.ATTACHMENT, settings_id__in=ready).exists()
            except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
                return 0
            return 1 if waiting else 0

        # Anhaenge nie im Request (bis 20 MB, zweimal hinaus), sondern im Dienst `run_schedules`.
        register_schedule("tickets.nextcloud_deck.attachments", label="tickets.nextcloud_deck.attachmentsSchedule",
                          every=attachments_due, job=sync.send_attachments, module=module)
        connect_receiver(ticket_event_created, hooks.on_ticket_event, module=module, dispatch_uid="tickets_nextcloud_deck_event")
        connect_receiver(customer_tickets_requested, hooks.on_customer_read, module=module,
                         dispatch_uid="tickets_nextcloud_deck_read")
        connect_receiver(attachment_created, hooks.on_attachment, module=module,
                         dispatch_uid="tickets_nextcloud_deck_attachment")
        from modules.tickets.public import ticket_merge_check

        connect_receiver(ticket_merge_check, hooks.merge_check, module=module, dispatch_uid="tickets_nextcloud_deck_merge")
