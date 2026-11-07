from django.apps import AppConfig


class FrappeConfig(AppConfig):
    """
    Frappe - die gemeinsame Stelle fuer alles, was auf Frappe laeuft (`docs/module/frappe/`).

    Ein System-Modul ohne App im Menue: die Verbindungsart `frappe`, eine Einstellungsseite
    (Einstellungen → Module → Frappe) mit dem Stand der Instanz und ihren Apps, und fuer die
    Erweiterungen der Module `public/`: ein Client, die installierten Apps und `require_apps`.

    Das Modul laedt vor den Erweiterungen (`activation.py`), meldet die Art `frappe` also zuerst
    an: solange es an ist, zeigt Einstellungen → Verbindungen seine Texte und seine Pruefung;
    Helpdesk und Frappe CRM melden dieselbe Art mit denselben Feldern weiter an
    (`docs/backend/verbindungen.md`, „Eine Art fuer mehrere Module“).
    """

    name = "modules.frappe.backend"
    label = "frappe"
    verbose_name = "Frappe"

    def ready(self):
        from core.backend.registry import ConnectionKind, register_connection_kind, register_router

        from .api import router
        from .instance import connection_in_use, test_connection

        module = "frappe"
        # Nur Sitzung: die Seite fragt mit dem Schluessel der Instanz nach aussen.
        register_router("/frappe", router, module=module, session_only=True)
        register_connection_kind(
            ConnectionKind(
                kind="frappe",
                label="frappe.connection.frappe",
                fields=(
                    {"name": "url", "label": "frappe.connection.url", "type": "url"},
                    {"name": "public_url", "label": "frappe.connection.publicUrl", "type": "text"},
                    {"name": "api_key", "label": "frappe.connection.apiKey", "type": "text",
                     "open": {"path": "/app/user", "label": "frappe.connection.apiKey.open"}},
                    {"name": "secret", "label": "frappe.connection.apiSecret", "type": "secret"},
                ),
                test=test_connection,
                in_use=connection_in_use,
            ),
            module=module,
        )
