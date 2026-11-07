"""
Was das Modul Frappe anderen Modulen und Erweiterungen anbietet - und nur das.

Wer hier importiert, braucht `frappe` in `depends_on` seiner `module.json` bzw. `extension.json`.

- `require_apps("tickets.helpdesk", ["helpdesk"])` im `ready()` einer Erweiterung: welche
  Frappe-Apps sie auf der Site braucht. Die Einstellungsseite zeigt „da“ oder „fehlt“; spaeter
  installiert das Modul daraus nach.
- `frappe_client(connection=None)`: der eine Client fuer Frappe (Blaettern, Fehlerklassen,
  `url(doctype, name)`), fuer die Verbindung des Moduls oder eine eigene.
- `frappe_message(response)`: die Meldung einer Fehlerantwort fuer Menschen - ohne `exception`/`exc`.
- `installed_apps(connection=None)`: `[{name, title, version, branch}]` der Site.
"""

from modules.frappe.backend.client import (
    Denied, Duplicate, FrappeClient, FrappeError, NotConfigured, NotFound, Rejected, Unreachable,
)
from modules.frappe.backend.client import _message as frappe_message
from modules.frappe.backend.instance import frappe_client, installed_apps
from modules.frappe.backend.requirements import require_apps, required_apps

__all__ = [
    "Denied", "Duplicate", "FrappeClient", "FrappeError", "NotConfigured", "NotFound", "Rejected", "Unreachable",
    "frappe_client", "frappe_message", "installed_apps", "require_apps", "required_apps",
]
