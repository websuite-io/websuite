from django.apps import AppConfig


class LeistungenImPortalConfig(AppConfig):
    """
    Leistungen im Portal - eine Erweiterung des Kunden-Portals (0.6, vorgezogen am 25.10.2026): was die
    eigene Organisation gekauft hat. Braucht das Modul Leistungen (`depends_on`); das Portal fragt
    `modules/leistungen/public/`, das nur Freigegebenes der Organisation herausgibt.
    """

    name = "modules.kundenportal.extensions.leistungen.backend"
    label = "kundenportal_leistungen"
    verbose_name = "Kunden-Portal: Leistungen"

    def ready(self):
        from core.backend.registry import register_router

        from modules.kundenportal.public import register_invoice_source, register_portal_summary

        from .api import InvoiceSource, router, summary

        register_router("/portal/services", router, module="kundenportal.leistungen", portal=True)
        # Rechte je Zugang (0.5): welche Rechnungen an den Leistungen hängen, die ein Zugang sieht.
        register_invoice_source(InvoiceSource(), module="kundenportal.leistungen")
        # Die Leistungen in Worten fuer die Fragen der Kunden an die KI (KI 0.3, `kundenportal.ki`).
        register_portal_summary("Leistungen", summary, module="kundenportal.leistungen")
