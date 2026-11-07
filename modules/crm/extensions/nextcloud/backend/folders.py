"""
Der Ordner am Kunden: Pfad saeubern, Verbindung finden, pruefen, anlegen - und der Anbieter fuer
`crm/public` (`organization_folder`).

**Pfad.** In den Dateien des Benutzers der Verbindung, mit `/` vorn: `/Kunden/Bäckerei Sonnenschein`.
Gesaeubert vom Core (`outbound.webdav.clean_path`): doppelte `/` und `/` am Ende fallen weg; abgelehnt
werden `.` und `..` als Stufe, Steuerzeichen, `\\`, die Wurzel selbst und mehr als `MAX_PATH` Zeichen.
So bleibt jeder Pfad unter den Dateien des Benutzers, auch wenn ein anderes Modul etwas anhaengt.

**Wurzelordner.** Setzt ein Administrator einen (`FolderSettings.root`, etwa `/Kunden`), muss jeder
Ordner darunter liegen (`inside_root`) - beim Eintragen, Anlegen und Einspielen einer Sicherung.
"""

from __future__ import annotations

from urllib.parse import quote

from django.core.exceptions import ValidationError

from core.backend.i18n import tr
from core.backend.outbound.webdav import PathError, clean_path  # noqa: F401 - Pfade saeubert der Core
from core.backend.platform import connections
from core.backend.platform.models import Connection

from .models import FolderSettings, OrganizationFolder
from .webdav import MISSING, NextcloudError, WebDav

KIND = "nextcloud"


def root() -> str:
    """Der Wurzelordner - leer: keine Einschraenkung."""
    found = FolderSettings.objects.filter(pk=1).values_list("root", flat=True).first()
    return found or ""


def inside_root(path: str, base: str | None = None) -> bool:
    """Liegt der (gesaeuberte) Pfad unter dem Wurzelordner? Die Wurzel selbst nicht."""
    base = root() if base is None else base
    return not base or path.startswith(base.rstrip("/") + "/")


def default_connection() -> Connection | None:
    """Die erste Verbindung der Art `nextcloud` - fuer Ordner ohne eigene Verbindung."""
    return Connection.objects.filter(kind=KIND).order_by("created_at").first()


def connection_for(folder: OrganizationFolder | None, connection_id: str = "") -> Connection | None:
    wanted = connection_id or (folder.connection_id if folder else "")
    if wanted:
        return connections.get(wanted, KIND)
    return default_connection()


def open_url(connection: Connection, path: str) -> str:
    """Wo der Ordner in Nextcloud aufgeht - `index.php` davor, damit es auch ohne schoene Adressen geht."""
    return f"{connection.url.strip().rstrip('/')}/index.php/apps/files/?dir={quote(path, safe='/')}"


def status(folder: OrganizationFolder | None) -> dict:
    """
    Wie es um den Ordner steht: `none` (kein Pfad), `no_connection`, `folder`, `missing`, `file`
    oder `error` (mit `detail`). Mit `url` zum Oeffnen, sobald es eine Verbindung gibt.
    """
    out = {"path": folder.path if folder else "", "connection_id": folder.connection_id if folder else "",
           "status": "none", "detail": "", "url": ""}
    if folder is None:
        return out
    connection = connection_for(folder)
    if connection is None:
        return {**out, "status": "no_connection"}
    out["url"] = open_url(connection, folder.path)
    try:
        out["status"] = WebDav.for_connection(connection).kind(folder.path)
    except NextcloudError as error:
        out.update(status="error", detail=str(error))
    return out


def create(folder: OrganizationFolder) -> None:
    connection = connection_for(folder)
    if connection is None:
        raise NextcloudError(tr("Keine Verbindung zu Nextcloud – unter Einstellungen → Verbindungen anlegen."))
    dav = WebDav.for_connection(connection)
    if dav.kind(folder.path) == MISSING:
        dav.make_folders(folder.path)


class FolderProvider:
    """Was `crm/public` `organization_folder(org_id)` herausgibt - ohne Netz, nur aus der Tabelle."""

    def folder(self, organization_id) -> dict | None:
        try:
            found = OrganizationFolder.objects.filter(organization_id=organization_id).first()
        except (ValueError, TypeError, ValidationError):
            return None
        if found is None or not found.path:
            return None
        connection = connection_for(found)
        if connection is None:
            return None
        return {"connection_id": str(connection.id), "path": found.path, "url": open_url(connection, found.path)}


def connection_in_use(connection) -> list[str]:
    used = OrganizationFolder.objects.filter(connection_id=str(connection.id)).exists()
    if not used and not OrganizationFolder.objects.filter(connection_id="").exists():
        return []
    if not used:
        first = default_connection()
        used = first is not None and first.pk == connection.pk
    return ["crm.nextcloud.connection.usedBy"] if used else []
