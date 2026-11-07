from django.apps import AppConfig


class DokumenteImPortalConfig(AppConfig):
    """
    Dokumente im Portal - eine Erweiterung des Kunden-Portals (1.0): Dateien, die das Team einer
    Organisation freigibt, im Portal zum Herunterladen; auf Wunsch je Unternehmen auch Uploads der Kunden.
    """

    name = "modules.kundenportal.extensions.dokumente.backend"
    label = "kundenportal_dokumente"
    verbose_name = "Kunden-Portal: Dokumente"

    def ready(self):
        from core.backend.registry import register_router

        from modules.kundenportal.public import register_export_part

        from .api import export_part, portal_router, team_router

        register_router("/portal/documents", portal_router, module="kundenportal.dokumente", portal=True)
        # Für das Team an der Organisation im CRM - nur mit Sitzung, nie mit Schlüssel.
        register_router("/kundenportal-dokumente", team_router, module="kundenportal.dokumente", session_only=True)
        # Eigene Daten mitnehmen: die Liste, die der Zugang sieht, und seine eigenen Uploads.
        register_export_part("dokumente", export_part, module="kundenportal.dokumente")
        # Die Grenze in Bytes je Tag zaehlt die Uploads der Kunden mit (wie Anhaenge an Anliegen).
        from modules.kundenportal.public import register_upload_bytes

        from .api import customer_upload_bytes

        register_upload_bytes("dokumente", customer_upload_bytes, module="kundenportal.dokumente")
        # Zusammenfuehren im CRM (0.8): die Dokumente haengen an der Kennung als Text - sie ziehen mit.
        from core.backend.registry import connect_receiver
        from modules.crm.public import organization_merge_check, organization_merged

        from .merging import check, merged

        connect_receiver(organization_merge_check, check, module="kundenportal.dokumente",
                         dispatch_uid="kundenportal_dokumente.merge_check")
        connect_receiver(organization_merged, merged, module="kundenportal.dokumente",
                         dispatch_uid="kundenportal_dokumente.merged")
