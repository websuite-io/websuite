from django.apps import AppConfig


class VaultwardenConfig(AppConfig):
    """
    Vaultwarden - eine Erweiterung von Zugänge: Sends (und später der Tresor) liegen dort.

    Label `zugaenge_vaultwarden`. Verbindungsart und Router gelten nur, solange sie und Zugänge
    eingeschaltet sind (`module="zugaenge.vaultwarden"`).
    """

    name = "modules.zugaenge.extensions.vaultwarden.backend"
    label = "zugaenge_vaultwarden"
    verbose_name = "Zugänge: Vaultwarden"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router

        from .api import router
        from .client import test_connection
        from .models import VaultwardenSettings

        module = "zugaenge.vaultwarden"
        register_router("/zugaenge/vaultwarden", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="vaultwarden",
                label="zugaenge.vaultwarden.connection.vaultwarden",
                fields=({"name": "url", "label": "zugaenge.vaultwarden.connection.url", "type": "url"},),
                test=test_connection,
                in_use=lambda connection: ["zugaenge.vaultwarden.connection.usedBy"]
                if VaultwardenSettings.objects.filter(connection_id=str(connection.id)).exists() else [],
            ),
            module=module,
        )
