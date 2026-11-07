"""
`/api/mcp-connections` - Einstellungen → Verbindungen → MCP-Server (Core 1.3.6).

Anlegen, Aendern, Pruefen und Loeschen einer MCP-Verbindung laufen wie bei jeder Verbindung ueber
`/api/connections` (Art `mcp`). Hier steht, was nur MCP hat: die Werkzeugliste mit ihren
Freigaben, das Protokoll der Aufrufe und die Vorschlaege der Module.

Nur fuer Administratoren, nur mit Sitzung (`SESSION_ONLY`, kein API-Schluessel), Aendern nur
frisch angemeldet. Auf einer Demo zu (`demo_gate.py`: nicht in der Erlaubnisliste).
"""

from django.contrib.auth.models import Group
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

from . import mcp_connections as mcp
from .connections_api import connection_info, find, require_admin
from .models import Connection, McpCall, McpRemoteTool

router = Router()


def tool_info(tool: McpRemoteTool) -> dict:
    return {
        "name": tool.name,
        "title": tool.title,
        "description": tool.description,
        "read_only_hint": tool.read_only_hint,
        "destructive_hint": tool.destructive_hint,
        "enabled": tool.enabled,
        "writes": tool.writes,
        "direct": tool.direct,
        "groups": list(tool.groups or []),
        "fetched_at": tool.fetched_at.isoformat() if tool.fetched_at else None,
    }


def overview() -> dict:
    connections = []
    for connection in Connection.objects.filter(kind=mcp.KIND):
        tools = McpRemoteTool.objects.filter(connection=connection)
        connections.append({**connection_info(connection), "prefix": mcp.prefix_of(connection),
                            "tools": [tool_info(t) for t in tools]})
    return {
        "connections": connections,
        "groups": sorted(Group.objects.values_list("name", flat=True)),
        "suggestions": mcp.suggestions(),
    }


@router.get("")
def mcp_overview(request):
    require_admin(request)
    return overview()


@router.put("/{connection_id}/tools")
def update_tool(request, connection_id: str, body: dict = Body(...)):
    """Die Freigabe eines Werkzeugs: an/aus, lesend/aendernd, ohne Rueckfrage, Gruppen."""
    require_admin(request)
    require_recent_login(request)
    connection = find(connection_id)
    if connection.kind != mcp.KIND:
        raise HttpError(404, tr("Diese Verbindung gibt es nicht."))
    tool = McpRemoteTool.objects.filter(connection=connection, name=str(body.get("name") or "")).first()
    if tool is None:
        raise HttpError(404, tr("Dieses Werkzeug gibt es nicht (mehr) - Verbindung prüfen."))
    for key in ("enabled", "writes", "direct"):
        if key in body:
            if not isinstance(body[key], bool):
                raise HttpError(400, tr("'{key}' muss wahr oder falsch sein.", key=key))
            setattr(tool, key, body[key])
    if "groups" in body:
        tool.groups = mcp.clean_groups(body["groups"])
    if not tool.writes:
        tool.direct = False
    tool.save()
    return overview()


@router.get("/calls")
def calls(request, connection: str = ""):
    """Die letzten Aufrufe - wer, Verbindung, Werkzeug, Weg, Erfolg, Dauer. Ohne Inhalte."""
    require_admin(request)
    query = McpCall.objects.all()
    if connection:
        query = query.filter(connection_id=find(connection).pk)
    return {"calls": [{
        "id": row.id, "at": row.created_at.isoformat(), "user": row.username, "connection": row.connection_label,
        "connection_id": str(row.connection_id) if row.connection_id else None, "tool": row.tool, "via": row.via,
        "ok": row.ok, "duration_ms": row.duration_ms, "error": row.error,
    } for row in query[:100]]}


@router.post("/suggestions")
def adopt_suggestion(request, body: dict = Body(...)):
    """Einen Vorschlag eines Moduls uebernehmen - die Werkzeuge bleiben aus, bis der Admin sie freigibt."""
    require_admin(request)
    require_recent_login(request)
    try:
        connection = mcp.adopt(str(body.get("source") or ""), str(body.get("id") or ""), request.user)
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    return {**overview(), "id": str(connection.id)}
