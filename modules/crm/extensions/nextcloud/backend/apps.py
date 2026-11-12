from django.apps import AppConfig


class NextcloudFolderConfig(AppConfig):
    """
    Nextcloud-Ordner - eine Erweiterung des CRM: an jeder Organisation der Pfad ihres Ordners in
    Nextcloud, geprueft und angelegt per WebDAV.

    Das Label ist `crm_nextcloud`. Router, Tabelle, Sicherung, Verbindungsart und der Anbieter fuer
    `organization_folder` gelten nur, solange sie eingeschaltet ist (`module="crm.nextcloud"`).
    """

    name = "modules.crm.extensions.nextcloud.backend"
    label = "crm_nextcloud"
    verbose_name = "CRM: Nextcloud-Ordner"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            register_backup,
            register_connection_kind,
            register_router,
            register_tables,
        )
        from modules.crm.public import register_folder_provider

        from .api import router
        from .backup_io import NextcloudFolderBackup
        from .folders import FolderProvider, connection_in_use
        from .tables import TABLES
        from .webdav import test_connection

        module = "crm.nextcloud"
        register_router("/crm/nextcloud", router, module=module, session_only=True)
        register_tables(TABLES, module=module)
        register_backup(NextcloudFolderBackup(), module=module)
        register_folder_provider(FolderProvider(), module=module)
        # Lesen fuer KI-Chat und MCP: was im Ordner einer Organisation liegt (`mcp_tools.py`).
        from core.backend.registry import register_mcp_tools

        from .mcp_tools import TOOLS

        register_mcp_tools(TOOLS, module=module)
        # Dieselbe Art wie bei Deck (`tickets.nextcloud_deck`), mit denselben Feldern - eine
        # Verbindung fuer beide; so gibt es sie auch ohne Deck.
        register_connection_kind(
            ConnectionKind(
                kind="nextcloud",
                label="crm.nextcloud.connection.nextcloud",
                fields=(
                    {"name": "url", "label": "crm.nextcloud.connection.url", "type": "url"},
                    {"name": "username", "label": "crm.nextcloud.connection.username", "type": "text"},
                    {"name": "secret", "label": "crm.nextcloud.connection.password", "type": "secret",
                     "open": {"path": "/settings/user/security", "label": "crm.nextcloud.connection.password.open"}},
                ),
                test=test_connection,
                in_use=connection_in_use,
            ),
            module=module,
        )
