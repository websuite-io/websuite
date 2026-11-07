from django.apps import AppConfig


class BausteineImPortalConfig(AppConfig):
    """
    Bausteine im Portal - eine Erweiterung des Kunden-Portals: das Team gibt die Fragen eines Bausteins frei,
    der Kunde beantwortet sie unter „Fragen für Sie“ und schickt sie an das Team. Braucht das Modul Projekte
    (`depends_on`) und dort die Erweiterung `projekte.bausteine` - ist die aus, gibt es keinen Anbieter
    (`asset_portal()`), und alles hier antwortet 404.

    Alles traegt die Kennung `kundenportal.bausteine`: Router, Grenze fuer Uploads, Teil der eigenen Daten,
    Meldungen in der Glocke.
    """

    name = "modules.kundenportal.extensions.bausteine.backend"
    label = "kundenportal_bausteine"
    verbose_name = "Kunden-Portal: Bausteine"

    def ready(self):
        from core.backend.registry import register_router
        from modules.kundenportal.public import register_export_part, register_mail_kind, register_upload_bytes

        from .api import MODULE, customer_upload_bytes, export_part, portal_router, team_router

        # Unter /portal wie die uebrigen Seiten des Portals; fuers Team nur mit Sitzung, nie mit Schluessel.
        register_router("/portal/bausteine", portal_router, module=MODULE, portal=True)
        register_router("/kundenportal-bausteine", team_router, module=MODULE, session_only=True)
        # Die Grenze in Bytes je Tag zaehlt Dateien an Bausteinen mit (wie Anhaenge und Dokumente).
        register_upload_bytes("bausteine", customer_upload_bytes, module=MODULE)
        # Eigene Daten mitnehmen: die freigegebenen Fragen mit Antworten.
        register_export_part("fragen", export_part, module=MODULE)
        # Die Mail an die Kunden bei einer Freigabe - jeder Zugang schaltet sie unter „Benachrichtigungen“ ab.
        register_mail_kind(MODULE, module=MODULE)
