from django.apps import AppConfig


class NextcloudConfig(AppConfig):
    """
    Deck-Aufgaben - eine Erweiterung des Dashboards: die Karten eines Boards aus Nextcloud Deck.

    Getrennt von `tickets.nextcloud_deck`, weil nicht jeder Deck fuer Tickets nutzt. Sie meldet
    die Verbindungsart `nextcloud` mit denselben Feldern an wie Deck und CRM - eine Verbindung fuer
    alle; so gibt es sie auch ohne die beiden. Router und Verbindungsart gelten nur, solange sie
    eingeschaltet ist (`module="dashboard.nextcloud"`).
    """

    name = "modules.dashboard.extensions.nextcloud.backend"
    label = "dashboard_nextcloud"
    verbose_name = "Dashboard: Deck-Aufgaben"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router

        from .api import check_connection, router

        module = "dashboard.nextcloud"
        register_router("/dashboard/nextcloud", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="nextcloud",
                label="dashboard.nextcloud.connection.nextcloud",
                fields=(
                    {"name": "url", "label": "dashboard.nextcloud.connection.url", "type": "url"},
                    {"name": "username", "label": "dashboard.nextcloud.connection.username", "type": "text"},
                    {"name": "secret", "label": "dashboard.nextcloud.connection.password", "type": "secret",
                     "open": {"path": "/settings/user/security", "label": "dashboard.nextcloud.connection.password.open"}},
                ),
                test=check_connection,
            ),
            module=module,
        )
