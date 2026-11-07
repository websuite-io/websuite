"""
Die Frappe-Instanz der WebSuite: welche Verbindung, ihr Stand, ihre Apps.

- `current_connection()`: die gewaehlte Verbindung `frappe` - ist keine gewaehlt und gibt es genau
  eine, diese (so greift eine Verbindung, die Helpdesk oder Frappe CRM schon angelegt haben).
- `frappe_client()`, `installed_apps()`: fuer die Erweiterungen der Module, ueber `public/`.
- `status()`: was die Einstellungsseite zeigt.
- `test_connection()`: die Pruefung der Verbindungsart `frappe`.
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.platform import connections
from core.backend.platform.models import Connection
from core.backend.registry.state import is_enabled

from .client import FrappeClient, FrappeError, NotConfigured
from .models import FrappeSettings
from .requirements import requirement_status

MODULE = "frappe"
#: Die Seite fragt mit kuerzerem Zeitlimit - sie soll nicht eine halbe Minute haengen.
STATUS_TIMEOUT = 10


def current_connection() -> Connection | None:
    chosen = FrappeSettings.load().connection_id
    if chosen:
        return connections.get(chosen, "frappe")
    found = list(Connection.objects.filter(kind="frappe")[:2])
    return found[0] if len(found) == 1 else None


def frappe_client(connection=None, *, purpose: str = MODULE) -> FrappeClient:
    """
    Ein Client fuer die Instanz - mit `connection` fuer diese Verbindung, sonst die des Moduls.
    Ist das Modul aus oder keine Verbindung da: `NotConfigured`.
    """
    if connection is None:
        if not is_enabled(MODULE):
            raise NotConfigured(tr("Das Modul Frappe ist ausgeschaltet."))
        connection = current_connection()
        if connection is None:
            raise NotConfigured(tr("Keine Verbindung zu Frappe gewählt."))
    return FrappeClient.for_connection(connection, purpose=purpose)


def installed_apps(connection=None) -> list[dict]:
    """Die Apps auf der Site - `[{name, title, version, branch}]`."""
    return frappe_client(connection).installed_apps()


def status() -> dict:
    connection = current_connection()
    chosen = FrappeSettings.load().connection_id
    out = {
        "connection_id": str(connection.id) if connection else chosen,
        "configured": connection is not None,
        "ok": False, "error": "", "user": "", "desk_url": "", "frappe_version": "", "apps": [],
    }
    installed: set[str] | None = None
    if connection is not None:
        try:
            client = FrappeClient.for_connection(connection, purpose=MODULE)
            client.timeout = STATUS_TIMEOUT
            out["user"] = client.logged_user()
            apps = client.installed_apps()
            routes = client.app_routes()
        except FrappeError as error:
            out["error"] = str(error)
        else:
            installed = {app["name"] for app in apps}
            out.update(ok=True, desk_url=client.url(),
                       frappe_version=next((a["version"] for a in apps if a["name"] == "frappe"), ""),
                       apps=[{**app, "url": client.page(routes[app["name"]]) if app["name"] in routes else ""}
                             for app in apps])
    out["requirements"] = requirement_status(installed)
    return out


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `frappe`: wer der Schluessel ist und welche Apps da sind."""
    try:
        client = FrappeClient.for_connection(connection, purpose=MODULE)
        user = client.logged_user()
        apps = client.installed_apps()
    except FrappeError as error:
        return {"ok": False, "detail": str(error)}
    version = next((a["version"] for a in apps if a["name"] == "frappe"), "")
    others = ", ".join(a["name"] for a in apps if a["name"] != "frappe") or "–"
    return {"ok": True, "detail": tr("angemeldet als {user} · Frappe {version} · Apps: {apps}", user=user,
                                     version=version or "?", apps=others)}


def connection_in_use(connection) -> list[str]:
    in_use = FrappeSettings.objects.filter(connection_id=str(connection.id)).exists()
    return ["frappe.connection.usedBy"] if in_use else []
