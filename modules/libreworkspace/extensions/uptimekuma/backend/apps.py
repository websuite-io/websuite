from django.apps import AppConfig


class UptimeKumaConfig(AppConfig):
    """
    Uptime Kuma - eine Erweiterung des Servers (Server 0.1.3): liest die Monitore ueber `/metrics`
    und meldet sie als Quelle der Seite „Gesundheit“ an (`register_monitor_source`). Nur lesend;
    eigene Tabellen hat sie nicht - die Ausfaelle schreibt das Modul.

    Aus heisst aus: Router und Quelle tragen die Kennung `libreworkspace.uptimekuma`.
    """

    name = "modules.libreworkspace.extensions.uptimekuma.backend"
    label = "libreworkspace_uptimekuma"
    verbose_name = "Server: Uptime Kuma"

    def ready(self):
        from core.backend.registry import register_router
        from modules.libreworkspace.public import register_monitor_source

        from . import kuma
        from .api import router

        module = "libreworkspace.uptimekuma"
        # Adresse und API-Schluessel - nur mit Sitzung, nie mit einem API-Schluessel.
        register_router("/libreworkspace/uptimekuma", router, module=module, session_only=True)
        register_monitor_source("uptimekuma", kuma.monitors, module=module)
