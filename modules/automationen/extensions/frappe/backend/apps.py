from django.apps import AppConfig


class FrappeAutomationenConfig(AppConfig):
    """
    Frappe - eine Erweiterung von Automationen: was in Frappe automatisch laeuft, sehen und
    schalten; Frappe als Ausloeser (Webhooks dort → Ereignisse hier) und als Ziel eigener Regeln
    (Werkzeuge: anlegen, Feld aendern, buchen, kommentieren).

    Das Label ist `automationen_frappe`. Router, Werkzeuge und Programm tragen die Kennung
    `automationen.frappe` - aus heisst aus (`docs/konzept/erweiterungen.md`).
    """

    name = "modules.automationen.extensions.frappe.backend"
    label = "automationen_frappe"
    verbose_name = "Automationen: Frappe"

    def ready(self):
        from core.backend.registry import register_mcp_tools, register_router
        from modules.automationen.public import register_provider

        from . import triggers
        from .actions import TOOLS
        from .api import hook_router, router
        from .provider import MODULE, PROVIDER

        # Legt drueben Webhooks mit unserem Geheimnis an und liest Frappe mit dem Schluessel der
        # Verbindung - nur mit Sitzung, nie mit einem API-Schluessel.
        register_router("/automationen/frappe", router, module=MODULE, session_only=True)
        # Der Webhook aus Frappe: oeffentlich, ohne CSRF - Token in der Adresse, Signatur mit dem
        # Geheimnis des Webhooks, Bremse (`api.hook`).
        register_router("/automationen/frappe/hook", hook_router, module=MODULE, public=True, webhook=True)
        register_mcp_tools(TOOLS, module=MODULE)
        register_provider(PROVIDER)
        # Die gewaehlten Ereignisse aus Frappe anmelden - aus der Datei im Datenordner, nicht aus der
        # Datenbank (die ist in `ready()` tabu); die Datenbank gilt, sobald eine Anfrage sie liest.
        triggers.register_cached_events()
