from django.apps import AppConfig


class CalendarConfig(AppConfig):
    """
    Kalender - eine Erweiterung des Dashboards: der Monat, auf Wunsch mit Terminen aus Nextcloud.

    Das Label ist `dashboard_calendar`. Wie `dashboard.nextcloud` meldet sie die Verbindungsart
    `nextcloud` mit denselben Feldern an - eine Verbindung fuer alle, auch ohne Deck oder CRM.
    Router und Verbindungsart gelten nur, solange sie eingeschaltet ist (`module="dashboard.calendar"`).
    """

    name = "modules.dashboard.extensions.calendar.backend"
    label = "dashboard_calendar"
    verbose_name = "Dashboard: Kalender"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router

        from .api import check_connection, router

        module = "dashboard.calendar"
        register_router("/dashboard/calendar", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="nextcloud",
                label="dashboard.calendar.connection.nextcloud",
                fields=(
                    {"name": "url", "label": "dashboard.calendar.connection.url", "type": "url"},
                    {"name": "username", "label": "dashboard.calendar.connection.username", "type": "text"},
                    {"name": "secret", "label": "dashboard.calendar.connection.password", "type": "secret",
                     "open": {"path": "/settings/user/security", "label": "dashboard.calendar.connection.password.open"}},
                ),
                test=check_connection,
            ),
            module=module,
        )
