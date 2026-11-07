from django.apps import AppConfig


class CockpitConfig(AppConfig):
    """
    Cockpit - eine Erweiterung des Servers (Server 0.1.5): die Adresse von Cockpit als Einstellung,
    der Zustand ueber die Erweiterung auf dem Server (`/api/v2/health/cockpit/`). Die WebSuite
    springt nur dorthin - Zugangsdaten zu Cockpit kennt sie nicht, eingebettet wird nichts.

    Aus heisst aus: der Router traegt die Kennung `libreworkspace.cockpit`.
    """

    name = "modules.libreworkspace.extensions.cockpit.backend"
    label = "libreworkspace_cockpit"
    verbose_name = "Server: Cockpit"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        # Nur mit Sitzung, nie mit einem API-Schluessel; Aendern mit frischer Anmeldung.
        register_router("/libreworkspace/cockpit", router, module="libreworkspace.cockpit", session_only=True)
