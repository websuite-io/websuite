from django.apps import AppConfig


class ErpnextConfig(AppConfig):
    """
    ERPNext - Rechnungen, Kunden und spaeter Personal aus ERPNext, gezeigt in der WebSuite.

    ERPNext rechnet und speichert; hier stehen Zuordnung und ein Zwischenspeicher der Rechnungen.
    Seit 26.10.2026 laeuft es ueber das Modul Frappe (`depends_on`): die Verbindung `frappe`, der
    gemeinsame Client und `require_apps` - die Einstellungsseite von Frappe zeigt, ob ERPNext auf der
    Site ist. Die eigene Art `erpnext` gibt es nicht mehr; Migration `0002` stellt alte Verbindungen um.
    """

    name = "modules.erpnext.backend"
    label = "erpnext"
    verbose_name = "ERPNext"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind, register_connection_kind, register_right, register_router, register_schedule,
        )
        from modules.frappe.public import require_apps

        from . import sync
        from .api import company_router, router
        from .models import ErpSettings

        module = "erpnext"
        require_apps(module, ["erpnext"])
        register_router("/erpnext", router, module=module)
        # Unternehmen ↔ Company in ERPNext (Stufe 5): nur Admins, nie mit Schluessel, frisch angemeldet.
        register_router("/erpnext/companies", company_router, module=module, session_only=True)
        # Rechnungen und offene Posten sehen - vergeben unter Einstellungen → Gruppen.
        register_right("erpnext.invoices", module=module)
        # Lesen fuer KI-Chat und MCP - mit demselben Recht (`mcp_tools.py`).
        from core.backend.registry import register_mcp_tools

        from .mcp_tools import TOOLS

        register_mcp_tools(TOOLS, module=module)
        # Dieselbe Art wie das Modul Frappe (gleiche Felder) - nur damit Loeschen weiss, dass die
        # Buchhaltung die Verbindung nutzt.
        register_connection_kind(
            ConnectionKind(
                kind="frappe",
                label="erpnext.connection.erpnext",
                fields=(
                    {"name": "url", "label": "erpnext.connection.url", "type": "url"},
                    {"name": "public_url", "label": "erpnext.connection.publicUrl", "type": "text"},
                    {"name": "api_key", "label": "erpnext.connection.apiKey", "type": "text",
                     "open": {"path": "/app/user", "label": "erpnext.connection.apiKey.open"}},
                    {"name": "secret", "label": "erpnext.connection.apiSecret", "type": "secret"},
                ),
                test=sync.test_connection,
                in_use=lambda connection: ["erpnext.connection.usedBy"]
                if ErpSettings.objects.filter(connection_id=str(connection.id)).exists() else [],
            ),
            module=module,
        )

        def interval() -> int:
            try:
                return 60 if sync.configured() else 0
            except Exception:  # Tabelle noch nicht angelegt
                return 0

        register_schedule("erpnext.sync", label="erpnext.schedule", every=interval, job=sync.run, module=module)
