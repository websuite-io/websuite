from django.apps import AppConfig


class ActivepiecesConfig(AppConfig):
    """
    Activepieces - eine Erweiterung von Automationen: dort laufen die Flows, dort bearbeitet man sie.

    Das Label ist `automationen_activepieces` (`<modul>_<name>`). Verbindungsart, Router und Programm
    gelten nur, solange sie und Automationen eingeschaltet sind (`module="automationen.activepieces"`).
    """

    name = "modules.automationen.extensions.activepieces.backend"
    label = "automationen_activepieces"
    verbose_name = "Automationen: Activepieces"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router
        from modules.automationen.public import register_provider

        from .api import router
        from .client import test_connection
        from .models import ActivepiecesSettings
        from .provider import PROVIDER

        module = "automationen.activepieces"
        register_router("/automationen/activepieces", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="activepieces",
                label="automationen.activepieces.connection.activepieces",
                fields=(
                    {"name": "url", "label": "automationen.activepieces.connection.url", "type": "url"},
                    {"name": "username", "label": "automationen.activepieces.connection.email", "type": "text"},
                    {"name": "secret", "label": "automationen.activepieces.connection.password", "type": "secret"},
                ),
                test=test_connection,
                in_use=lambda connection: ["automationen.activepieces.connection.usedBy"]
                if ActivepiecesSettings.objects.filter(connection_id=str(connection.id)).exists() else [],
            ),
            module=module,
        )
        register_provider(PROVIDER)
        # Activepieces selbst: auf dem Server installieren lassen (Libre Workspace), `app/docker-compose.yml`.
        from pathlib import Path

        from core.backend.registry import AppTemplate, register_app_template

        register_app_template(AppTemplate(
            id="activepieces", name="Activepieces", description="Automationen für die WebSuite – Flows aus Bausteinen",
            compose=Path(__file__).resolve().parent.parent / "app" / "docker-compose.yml",
            subdomain="activepieces", port=12780, ram_mb=2048, disk_mb=4096,
        ), module=module)
