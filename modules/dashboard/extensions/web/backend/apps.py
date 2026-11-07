from django.apps import AppConfig


class WebConfig(AppConfig):
    """
    Dienste, Wetter und Neuigkeiten - eine Erweiterung des Dashboards: die Daten der Widgets
    „Dienste“, „Wetter“ und „Neuigkeiten“, vom Server abgerufen.

    Das Label ist `dashboard_web`. Der Router gilt nur, solange sie und das Dashboard
    eingeschaltet sind (`module="dashboard.web"`), und nur mit Sitzung (`session_only`): ein
    Schluessel soll den Server nichts nach aussen abrufen lassen.
    """

    name = "modules.dashboard.extensions.web.backend"
    label = "dashboard_web"
    verbose_name = "Dashboard: Dienste, Wetter und Neuigkeiten"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        register_router("/dashboard/web", router, module="dashboard.web", session_only=True)
