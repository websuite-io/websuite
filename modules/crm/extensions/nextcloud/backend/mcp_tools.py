"""
Was eine KI ueber MCP und im Chat mit dem Nextcloud-Ordner einer Organisation tun kann - nur lesen: auflisten, was
darin liegt (`crm_nextcloud_files`).

Nur fuer Organisationen, die das Konto sieht (`visible_organizations`, getrennte Kartei), nur im eingetragenen Ordner
und darunter (Pfade saeubert der Core, `..` gibt es nicht), mit der Verbindung des Ordners. Inhalte von Dateien liest
das Werkzeug nicht - es nennt Namen, Groesse, Datum und den Link zum Oeffnen in Nextcloud.
"""

from core.backend.i18n import tr
from core.backend.registry import McpTool, McpToolError
from modules.crm.public import visible_organizations

from . import folders
from .models import OrganizationFolder
from .webdav import NextcloudError, WebDav

#: Hoechstens so viele Eintraege je Antwort.
LIMIT = 200


def files(user, arguments: dict) -> dict:
    organization_id = str(arguments.get("organization_id") or "")
    try:
        organization = visible_organizations(user).filter(pk=organization_id).first() if organization_id else None
    except Exception:  # noqa: BLE001 - keine gueltige Kennung
        organization = None
    if organization is None:
        raise McpToolError(tr("Diese Organisation gibt es nicht."))
    folder = OrganizationFolder.objects.filter(organization_id=organization.pk).first()
    if folder is None or not folder.path:
        return {"organization": organization.name, "folder": None, "entries": []}
    sub = str(arguments.get("subfolder") or "").strip().strip("/")
    try:
        path = folders.clean_path(f"{folder.path}/{sub}" if sub else folder.path)
    except folders.PathError as error:
        raise McpToolError(str(error)) from error
    if path != folder.path and not folders.inside_root(path, folder.path):
        raise McpToolError(tr("Nur im Ordner der Organisation."))
    connection = folders.connection_for(folder)
    if connection is None:
        raise McpToolError(tr("Keine Verbindung zu Nextcloud – unter Einstellungen → Verbindungen anlegen."))
    try:
        entries = WebDav.for_connection(connection).list(path)
    except NextcloudError as error:
        raise McpToolError(str(error)) from error
    if entries is None:
        return {"organization": organization.name, "folder": path, "missing": True, "entries": []}
    rows = [{"name": e.name, "folder": e.folder, "size": e.size, "modified": e.modified,
             "url": folders.open_url(connection, e.path if e.folder else path)} for e in entries[:LIMIT]]
    return {"organization": organization.name, "folder": path, "entries": rows, "more": len(entries) > LIMIT}


TOOLS = [
    McpTool(
        name="crm_nextcloud_files",
        title="Dateien im Nextcloud-Ordner",
        description="Was im Nextcloud-Ordner einer Organisation liegt (Name, Ordner ja/nein, Größe, Datum, Link) - "
                    "wahlweise in einem Unterordner. Nur Namen, keine Inhalte; höchstens 200 Einträge. "
                    "organization_id aus crm_search.",
        input_schema={"type": "object", "properties": {
            "organization_id": {"type": "string", "description": "Kennung der Organisation (UUID)"},
            "subfolder": {"type": "string", "description": "Unterordner im Ordner der Organisation, etwa Verträge/2026"},
        }, "required": ["organization_id"]},
        handler=files, module="crm.nextcloud",
    ),
]
