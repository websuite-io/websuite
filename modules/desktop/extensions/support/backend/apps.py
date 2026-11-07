from django.apps import AppConfig


class SupportConfig(AppConfig):
    """
    Links und Support - eine Erweiterung des Desktops: rechts in der Kopfzeile eigene Links und wie
    man den Support erreicht. Die Adresse bleibt `/api/desktop/footer`, die Tabelle `desktop_footer`.
    """

    name = "modules.desktop.extensions.support.backend"
    label = "desktop_support"
    verbose_name = "Desktop: Links und Support"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        register_router("/desktop/footer", router, module="desktop.support")
