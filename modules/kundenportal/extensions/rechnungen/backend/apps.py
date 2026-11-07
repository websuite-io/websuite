from django.apps import AppConfig


class RechnungenImPortalConfig(AppConfig):
    """
    Rechnungen im Portal - eine Erweiterung des Kunden-Portals (Kunden-Portal 0.4): die gebuchten
    Rechnungen der eigenen Organisation und ihr PDF. Braucht die Buchhaltung (`depends_on`); das
    Portal kennt ERPNext nicht, es fragt `modules/erpnext/public/`.
    """

    name = "modules.kundenportal.extensions.rechnungen.backend"
    label = "kundenportal_rechnungen"
    verbose_name = "Kunden-Portal: Rechnungen"

    def ready(self):
        from core.backend.registry import register_router

        from modules.kundenportal.public import register_export_part, register_portal_summary

        from .api import export_part, router, summary, team_router

        # Unter /portal wie die uebrigen Seiten des Portals - die Portal-Tuer laesst Router der
        # Erweiterungen des eigenen Moduls zu.
        register_router("/portal/invoices", router, module="kundenportal.rechnungen", portal=True)
        # Die Einstellung fuer Admins (Einstellungen des CRM) - nur mit Sitzung, nie mit Schluessel.
        register_router("/kundenportal-rechnungen", team_router, module="kundenportal.rechnungen", session_only=True)
        # Die Rechnungen in Worten fuer die Fragen der Kunden an die KI (KI 0.3, `kundenportal.ki`) - nur mit Recht.
        register_portal_summary("Rechnungen", summary, module="kundenportal.rechnungen")
        # Eigene Daten mitnehmen (Kunden-Portal 1.0): die Rechnungen, die der Zugang sieht, als Liste.
        register_export_part("rechnungen", export_part, module="kundenportal.rechnungen")

        # Leistungstest (Core 1.3.8, Kunden-Portal 1.0): 1 000 Rechnungen an der Organisation von `kunde-demo`.
        from core.backend.registry import register_demo_data, register_load_check

        from . import loadchecks

        for check in loadchecks.CHECKS:
            register_load_check("kundenportal.rechnungen", check["name"],
                                **{k: v for k, v in check.items() if k != "name"})
        register_demo_data("kundenportal.rechnungen", create=loadchecks.create, clear=loadchecks.clear,
                           label="kundenportal.rechnungen.demo", order=91, after=("kundenportal",))
