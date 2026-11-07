from django.apps import AppConfig


class UmamiConfig(AppConfig):
    """
    Besucher aus Umami - eine Erweiterung der Kampagnen: Besucher je Kampagne in der Uebersicht und
    der Weg des Leads. Braucht das Modul Webseiten (`depends_on`), das Umami anbindet; die
    Kampagnen selbst brauchen es dann nicht. Die Tabelle heisst weiter `kampagnen_leadjourney`.
    """

    name = "modules.kampagnen.extensions.umami.backend"
    label = "kampagnen_umami"
    verbose_name = "Kampagnen: Besucher aus Umami"

    def ready(self):
        from core.backend.registry import register_router
        from modules.kampagnen.public import register_visitor_source

        from .api import router
        from .provider import UmamiVisitors

        module = "kampagnen.umami"
        register_router("/kampagnen/journey", router, module=module)
        register_visitor_source(UmamiVisitors(), module=module)
