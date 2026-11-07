from django.apps import AppConfig


class ProjekteImPortalConfig(AppConfig):
    """
    Projekte im Portal - eine Erweiterung des Kunden-Portals: Projektstand fuer Kunden und die Wahl
    des Projekts bei einem neuen Anliegen. Braucht das Modul Projekte (`depends_on`); das Portal
    selbst braucht es dann nicht.
    """

    name = "modules.kundenportal.extensions.projekte.backend"
    label = "kundenportal_projekte"
    verbose_name = "Kunden-Portal: Projekte"

    def ready(self):
        from core.backend.registry import connect_receiver, register_router
        from modules.kundenportal.public import (
            customer_ticket_created, customer_ticket_parent, register_portal_summary, register_project_source,
        )

        from .api import ProjectSource, on_customer_ticket_created, parent_of_customer_ticket, router, summary

        module = "kundenportal.projekte"
        # Unter /portal wie die uebrigen Seiten des Portals - die Portal-Tuer laesst Router der
        # Erweiterungen des eigenen Moduls zu.
        register_router("/portal/projects", router, module=module, portal=True)
        # Rechte je Zugang (0.5): welche Projekte man vergeben kann, zu welchem Projekt ein Anliegen gehört.
        register_project_source(ProjectSource(), module=module)
        connect_receiver(customer_ticket_created, on_customer_ticket_created, module=module,
                         dispatch_uid="kundenportal_projekte_ticket")
        connect_receiver(customer_ticket_parent, parent_of_customer_ticket, module=module,
                         dispatch_uid="kundenportal_projekte_ticket_parent")
        # Die Projekte in Worten fuer die Fragen der Kunden an die KI (KI 0.3, `kundenportal.ki`).
        register_portal_summary("Projekte", summary, module=module)
