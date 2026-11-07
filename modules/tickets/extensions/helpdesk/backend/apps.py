from django.apps import AppConfig


class HelpdeskConfig(AppConfig):
    """
    Frappe Helpdesk - eine Erweiterung der Tickets: der Helpdesk ist die Quelle.

    Das Label ist `tickets_helpdesk` (`<modul>_<name>`): daran haengen Tabellen und Migrationen.
    Router, Zeitplan und Signale gelten nur, solange sie und die Tickets eingeschaltet sind
    (`module="tickets.helpdesk"`).

    Die Verbindungsart `frappe` meldet auch das CRM an (Frappe CRM) - eine Verbindung fuer beide,
    der Core fuehrt die Anmeldungen zusammen. Solange das Modul `frappe` an ist (`depends_on`),
    zeigt die Art dessen Texte und Pruefung; jede bringt ihre eigenen Texte mit.
    """

    name = "modules.tickets.extensions.helpdesk.backend"
    label = "tickets_helpdesk"
    verbose_name = "Tickets: Frappe Helpdesk"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            connect_receiver,
            register_connection_kind,
            register_router,
            register_schedule,
        )
        from modules.tickets.public import attachment_created, customer_tickets_requested, ticket_event_created
        from modules.frappe.public import require_apps

        from . import hooks, sync
        from .api import router
        from .helpdesk import test_connection
        from .models import HelpdeskSettings

        module = "tickets.helpdesk"
        # Welche Frappe-App auf der Site sein muss - das Modul Frappe zeigt „da“ oder „fehlt“.
        require_apps(module, ["helpdesk"])
        # Einstellungen mit dem Zugang einer Verbindung - nur mit Sitzung, nie mit einem API-Schluessel.
        register_router("/tickets/helpdesk", router, module=module, session_only=True)
        register_connection_kind(
            ConnectionKind(
                kind="frappe",
                label="tickets.helpdesk.connection.frappe",
                fields=(
                    {"name": "url", "label": "tickets.helpdesk.connection.url", "type": "url"},
                    {"name": "public_url", "label": "tickets.helpdesk.connection.publicUrl", "type": "text"},
                    {"name": "api_key", "label": "tickets.helpdesk.connection.apiKey", "type": "text",
                     "open": {"path": "/app/user", "label": "tickets.helpdesk.connection.apiKey.open"}},
                    {"name": "secret", "label": "tickets.helpdesk.connection.apiSecret", "type": "secret"},
                ),
                test=test_connection,
                in_use=hooks.connection_in_use,
            ),
            module=module,
        )

        def interval() -> int:
            """Der kleinste Abstand der bereiten Konfigurationen (je Unternehmen eine) - ohne: nie."""
            try:
                minutes = [s.interval_minutes for s in HelpdeskSettings.ready_ones()]
            except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
                return 0
            return min(minutes) if minutes else 0

        register_schedule("tickets.helpdesk.sync", label="tickets.helpdesk.schedule", every=interval,
                          job=sync.run, module=module)
        connect_receiver(ticket_event_created, hooks.on_ticket_event, module=module, dispatch_uid="tickets_helpdesk_event")
        connect_receiver(customer_tickets_requested, hooks.on_customer_read, module=module,
                         dispatch_uid="tickets_helpdesk_read")
        connect_receiver(attachment_created, hooks.on_attachment, module=module, dispatch_uid="tickets_helpdesk_attachment")
        from modules.tickets.public import ticket_merge_check

        connect_receiver(ticket_merge_check, hooks.merge_check, module=module, dispatch_uid="tickets_helpdesk_merge")
