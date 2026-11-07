"""
Der Draht zu ERPNext - seit 26.10.2026 der gemeinsame Frappe-Client aus dem Modul `frappe`.

ERPNext ist eine Frappe-App; die Buchhaltung spricht ueber die Verbindung `frappe` mit ihr
(`modules.frappe.public`), wie Frappe CRM und Helpdesk. Welche Verbindung:

1. die in den Einstellungen der Buchhaltung gewaehlte (`ErpSettings.connection_id`) - eine der Art
   `frappe` oder, von frueher, `erpnext` (Migration `0002` stellt sie auf `frappe` um; eine alte,
   die etwa aus einer Sicherung zurueckkommt, wird weiter gelesen);
2. sonst die Verbindung des Moduls Frappe (Einstellungen → Module → Frappe).

`ErpError` bleibt der Name, unter dem Aufrufer Fehler fangen - es ist `FrappeError`.
"""

from __future__ import annotations

from core.backend.platform import connections
from core.backend.platform.models import Connection
from modules.frappe.public import FrappeClient, FrappeError, frappe_client

MODULE = "erpnext"
#: Die Art von frueher - Felder wie `frappe` (Adresse, API-Schluessel, Geheimnis), ohne Browser-Adresse.
LEGACY_KIND = "erpnext"
KINDS = ("frappe", LEGACY_KIND)

ErpError = FrappeError


def chosen_connection(connection_id: str) -> Connection | None:
    """Die gewaehlte Verbindung, wenn es sie (als `frappe` oder `erpnext`) noch gibt."""
    found = connections.get(connection_id) if connection_id else None
    return found if found is not None and found.kind in KINDS else None


def client_for(connection_id: str = "") -> FrappeClient:
    """Der Client der Buchhaltung - `NotConfigured` (ein `ErpError`), wenn es keine Verbindung gibt."""
    connection = chosen_connection(connection_id)
    if connection is not None:
        return FrappeClient.for_connection(connection, purpose=MODULE)
    return frappe_client(purpose=MODULE)
