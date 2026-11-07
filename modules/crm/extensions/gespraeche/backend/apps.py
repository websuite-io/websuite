from django.apps import AppConfig


class CrmGespraecheConfig(AppConfig):
    """
    Gespraeche - eine Erweiterung des CRM: Opening, Setting, Closing und Kundenmeetings an der
    Organisation, mit Notizen aus Vorlagen, Transkripten und Aufnahmen.

    Alles traegt die Kennung `crm.gespraeche` - Router, Tabellen, Sicherung, MCP-Werkzeuge und das
    Signal, das lokale Dateien mit ihrer Zeile loescht. Ist sie aus, sperrt der Core es („aus heisst
    aus“) - bis auf dieses Aufraeumen (`cleanup=True`): Geloeschtes geht auch dann von der Platte. Sie importiert aus dem Core, aus sich selbst und aus `modules.crm.public`; den Kundenordner
    in Nextcloud kennt sie nur ueber `crm/public.organization_folder`.
    """

    name = "modules.crm.extensions.gespraeche.backend"
    label = "crm_gespraeche"
    verbose_name = "CRM: Gespräche"

    def ready(self):
        from django.db.models.signals import post_delete

        from core.backend.registry import (
            connect_receiver, register_backup, register_mcp_tools, register_router, register_tables,
        )

        from .api import router
        from .backup_io import ConversationBackup
        from .mcp_tools import TOOLS
        from .settings_api import router as settings_router
        from .storage import remove_local
        from .tables import TABLES

        module = "crm.gespraeche"
        register_router("/crm/gespraeche", router, module=module)
        # Nur mit Sitzung - siehe `settings_api.py`.
        register_router("/crm/gespraeche/einstellungen", settings_router, module=module, session_only=True)
        register_tables(TABLES, module=module)
        register_backup(ConversationBackup(), module=module)
        register_mcp_tools(TOOLS, module=module)
        connect_receiver(post_delete, remove_local, module=module, dispatch_uid="crm_gespraeche_remove_file",
                         cleanup=True)
