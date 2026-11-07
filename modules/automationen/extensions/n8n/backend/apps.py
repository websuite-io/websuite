from django.apps import AppConfig


class N8nConfig(AppConfig):
    """
    n8n - eine Erweiterung von Automationen: dort laufen die Workflows, dort bearbeitet man sie.

    Das Label ist `automationen_n8n` (`<modul>_<name>`). Verbindungsart, Router und Programm gelten
    nur, solange sie und Automationen eingeschaltet sind (`module="automationen.n8n"`).
    """

    name = "modules.automationen.extensions.n8n.backend"
    label = "automationen_n8n"
    verbose_name = "Automationen: n8n"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router
        from modules.automationen.public import register_provider

        from .api import router
        from .client import test_connection
        from .models import N8nSettings
        from .provider import PROVIDER

        module = "automationen.n8n"
        register_router("/automationen/n8n", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="n8n",
                label="automationen.n8n.connection.n8n",
                fields=(
                    {"name": "url", "label": "automationen.n8n.connection.url", "type": "url"},
                    {"name": "secret", "label": "automationen.n8n.connection.apiKey", "type": "secret",
                     "open": {"path": "/settings/api", "label": "automationen.n8n.connection.apiKey.open"}},
                ),
                test=test_connection,
                in_use=lambda connection: ["automationen.n8n.connection.usedBy"]
                if N8nSettings.objects.filter(connection_id=str(connection.id)).exists() else [],
            ),
            module=module,
        )
        register_provider(PROVIDER)
        # n8n selbst: auf dem Server installieren lassen (Libre Workspace), `app/docker-compose.yml`.
        from pathlib import Path

        from core.backend.registry import AppTemplate, register_app_template

        register_app_template(AppTemplate(
            id="n8n", name="n8n", description="Automationen für die WebSuite – Workflows aus Bausteinen",
            compose=Path(__file__).resolve().parent.parent / "app" / "docker-compose.yml",
            subdomain="n8n", port=12781, ram_mb=1024, disk_mb=2048,
        ), module=module)
