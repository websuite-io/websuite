"""
MCP-Verbindungen (Core 1.3.6): die WebSuite als Client fremder MCP-Server.

Eine MCP-Verbindung ist eine Verbindung wie jede andere (`core.Connection`, Art `mcp`, unter
Einstellungen → Verbindungen): Adresse, Zugang, Geheimnis am Server. Dazu kommen hier:

- **Werkzeugliste mit Zwischenspeicher** (`McpRemoteTool`): beim Pruefen `initialize` und
  `tools/list`; neue Werkzeuge sind aus, bis der Admin sie freigibt.
- **Freigabe je Werkzeug**: an/aus, lesend/aendernd, je Gruppe (die Gruppen von Django, genannt
  wie bei der Freigabe der Module - kein zweites Rechtesystem), und ob ein aenderndes Werkzeug
  ohne Rueckfrage laufen darf (`direct`).
- **Aufrufen** (`call`) - nur, was freigegeben ist, mit dem Client im Core (`outbound/mcp.py`),
  jeder Aufruf im Protokoll (`McpCall`) ohne Inhalte. Die Antwort ist **Daten**: nur Text und
  strukturierte Daten, gekuerzt.
- **Vorschlaege** von Modulen (`register_mcp_source`): der Admin uebernimmt sie, nichts wird
  von selbst aktiv.

Der Core kennt hier keinen Dienst und kein Modul.
"""

from __future__ import annotations

import json
import logging
import re
import time

from django.db import transaction
from django.utils import timezone

from core.backend.i18n import tr
from core.backend.outbound import OutboundError
from core.backend.outbound import mcp as client
from core.backend.registry import MCP_SOURCES, ConnectionKind
from core.backend.registry.access import ADMINS, EVERYONE, user_groups
from core.backend.registry.state import is_enabled

from .models import Connection, McpCall, McpRemoteTool

log = logging.getLogger(__name__)

KIND = "mcp"
AUTH_CHOICES = ("none", "bearer", "header", "basic")
TRANSPORT_CHOICES = ("http", "sse")
#: Das Kuerzel vor den Werkzeugen beim Durchreichen: `<kuerzel>__<werkzeug>`.
PREFIX = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")
SEPARATOR = "__"
#: Eine eigene Kopfzeile darf keine sein, die der Client selbst setzt oder die die Verbindung lenkt.
HEADER_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,63}$")
RESERVED_HEADERS = {
    "host", "content-type", "content-length", "accept", "connection", "transfer-encoding", "cookie",
    "mcp-session-id", "mcp-protocol-version", "user-agent", client.HOP_HEADER.lower(),
}
#: Grenzen fuer Text eines fremden Servers - er ist Text, keine Anweisung.
NAME_MAX, TITLE_MAX, DESCRIPTION_MAX, SCHEMA_MAX = 128, 200, 1000, 20_000
TOOL_NAME = re.compile(r"^[A-Za-z0-9_.\-]{1,128}$")
#: So viel einer Antwort geht an den Aufrufer weiter.
RESULT_MAX = 100_000
#: So viele Eintraege bleiben im Protokoll.
KEEP_CALLS = 5000

FIELDS = (
    {"name": "url", "label": "connections.mcp.url", "type": "url"},
    {"name": "transport", "label": "connections.mcp.transport", "type": "select", "choices": [
        {"value": "http", "label": "connections.mcp.transport.http"},
        {"value": "sse", "label": "connections.mcp.transport.sse"},
    ]},
    {"name": "auth", "label": "connections.mcp.auth", "type": "select", "choices": [
        {"value": "bearer", "label": "connections.mcp.auth.bearer"},
        {"value": "header", "label": "connections.mcp.auth.header"},
        {"value": "basic", "label": "connections.mcp.auth.basic"},
        {"value": "none", "label": "connections.mcp.auth.none"},
    ]},
    {"name": "header", "label": "connections.mcp.header", "type": "text", "when": {"auth": ["header"]}},
    {"name": "user", "label": "connections.mcp.user", "type": "text", "when": {"auth": ["basic"]}},
    {"name": "secret", "label": "connections.mcp.secret", "type": "secret", "when": {"auth": ["bearer", "header", "basic"]}},
    {"name": "prefix", "label": "connections.mcp.prefix", "type": "text", "hint": "connections.mcp.prefix.hint"},
    {"name": "allow_private", "label": "connections.mcp.allowPrivate", "type": "toggle",
     "hint": "connections.mcp.allowPrivate.hint"},
)


class McpCallRefused(Exception):
    """Nicht freigegeben, nicht erlaubt oder gescheitert - mit einem Satz fuer Mensch oder Modell."""

    def __init__(self, message: str, code: str = "error"):
        super().__init__(message)
        self.code = code


# --- Text eines fremden Servers ------------------------------------------------------------------

_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f​-‏‪-‮⁦-⁩]")


def plain(value, limit: int) -> str:
    """Text eines fremden Servers: nur Zeichenkette, ohne Steuer- und Richtungszeichen, gekuerzt."""
    text = _CONTROL.sub("", value if isinstance(value, str) else "").strip()
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _schema(value) -> dict:
    if not isinstance(value, dict):
        return {"type": "object"}
    try:
        size = len(json.dumps(value))
    except (TypeError, ValueError):
        return {"type": "object"}
    return value if size <= SCHEMA_MAX else {"type": "object"}


# --- Art, Zugang, Pruefen -----------------------------------------------------------------------


def slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:24].strip("-")
    return value or "mcp"


def options(connection: Connection) -> dict:
    return connection.options if isinstance(connection.options, dict) else {}


def prefix_of(connection: Connection) -> str:
    return str(options(connection).get("prefix") or "")


def clean(connection: Connection) -> None:
    """Was nur diese Art weiss - vor dem Speichern (`ConnectionKind.clean`)."""
    opts = dict(options(connection))
    opts["auth"] = opts.get("auth") or "bearer"
    opts["transport"] = opts.get("transport") or "http"
    if opts["auth"] not in AUTH_CHOICES or opts["transport"] not in TRANSPORT_CHOICES:
        raise ValueError(tr("Zugang oder Transport gibt es so nicht."))
    if opts["auth"] == "header":
        name = str(opts.get("header") or "").strip()
        if not HEADER_NAME.match(name) or name.lower() in RESERVED_HEADERS:
            raise ValueError(tr("Diese Kopfzeile geht nicht - etwa X-Api-Key."))
        opts["header"] = name
    else:
        opts.pop("header", None)
    if opts["auth"] == "basic":
        user = str(opts.get("user") or "").strip()
        if not user or ":" in user:
            raise ValueError(tr("Der Benutzername fehlt (ohne Doppelpunkt)."))
        opts["user"] = user[:150]
    else:
        opts.pop("user", None)
    if opts["auth"] == "none":
        connection.secret = ""
    elif not connection.secret:
        raise ValueError(tr("Das Geheimnis fehlt."))
    prefix = str(opts.get("prefix") or "").strip().lower() or slug(connection.label)
    if not PREFIX.match(prefix):
        raise ValueError(tr("Das Kürzel: Kleinbuchstaben, Ziffern und Bindestrich, höchstens 24 Zeichen."))
    taken = Connection.objects.filter(kind=KIND).exclude(pk=connection.pk)
    if any(prefix_of(other) == prefix for other in taken):
        raise ValueError(tr("Das Kürzel {prefix} nutzt schon eine andere MCP-Verbindung.", prefix=prefix))
    opts["prefix"] = prefix
    opts["allow_private"] = opts.get("allow_private") is True
    connection.options = opts


def target(connection: Connection) -> client.Target:
    """Adresse und Kopfzeilen des Zugangs - das Geheimnis nur hier, nie in einer Antwort."""
    opts = options(connection)
    auth = opts.get("auth") or "bearer"
    headers = {}
    if auth == "bearer" and connection.secret:
        headers["Authorization"] = f"Bearer {connection.secret}"
    elif auth == "header" and connection.secret and opts.get("header"):
        headers[str(opts["header"])] = connection.secret
    elif auth == "basic" and connection.secret:
        import base64

        pair = f"{opts.get('user') or ''}:{connection.secret}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(pair).decode()
    return client.Target(url=connection.url, headers=headers, transport=opts.get("transport") or "http",
                         public_only=opts.get("allow_private") is not True)


def refresh_tools(connection: Connection) -> tuple[dict, int]:
    """`initialize` und `tools/list`, dann die Werkzeugliste abgleichen. Die Freigaben bleiben."""
    with client.Session(target(connection)) as session:
        tools = session.list_tools()
        server = session.server
    now = timezone.now()
    seen = set()
    with transaction.atomic():
        known = {tool.name: tool for tool in McpRemoteTool.objects.filter(connection=connection)}
        for raw in tools:
            name = raw.get("name")
            if not isinstance(name, str) or not TOOL_NAME.match(name) or name in seen:
                continue
            seen.add(name)
            hints = raw.get("annotations") if isinstance(raw.get("annotations"), dict) else {}
            read_only = hints.get("readOnlyHint") if isinstance(hints.get("readOnlyHint"), bool) else None
            destructive = hints.get("destructiveHint") if isinstance(hints.get("destructiveHint"), bool) else None
            values = {
                "title": plain(raw.get("title") or hints.get("title"), TITLE_MAX),
                "description": plain(raw.get("description"), DESCRIPTION_MAX),
                "input_schema": _schema(raw.get("inputSchema")),
                "read_only_hint": read_only, "destructive_hint": destructive, "fetched_at": now,
            }
            tool = known.get(name)
            if tool is None:
                # Neu: aus, und aendernd, solange der Server nicht ausdruecklich „nur lesen“ sagt.
                McpRemoteTool.objects.create(connection=connection, name=name, writes=read_only is not True, **values)
            else:
                for key, value in values.items():
                    setattr(tool, key, value)
                tool.save()
        McpRemoteTool.objects.filter(connection=connection).exclude(name__in=seen).delete()
    return server, len(seen)


def test(connection: Connection) -> dict:
    """Der Pruefen-Knopf: verbinden, aushandeln, Werkzeuge holen und zwischenspeichern."""
    try:
        server, count = refresh_tools(connection)
    except OutboundError as error:
        return {"ok": False, "detail": str(error)}
    name = server.get("name") or connection.label
    return {"ok": True, "detail": tr("{name}: {count} Werkzeuge", name=name, count=count),
            "extra": {"tools": count, "server": server}}


def in_use(connection: Connection) -> list[str]:
    on = McpRemoteTool.objects.filter(connection=connection, enabled=True).count()
    return ["connections.mcp.inUse"] if on else []


KIND_SPEC = ConnectionKind(KIND, "connections.mcp.label", FIELDS, test, module="core", in_use=in_use, clean=clean)


# --- Freigabe ------------------------------------------------------------------------------------


def clean_groups(groups) -> list[str]:
    """Wie bei der Freigabe der Module: Namen, `*` (alle) oder `@admin` (nur Administratoren)."""
    if not isinstance(groups, (list, tuple)):
        return []
    cleaned = sorted({str(g).strip()[:150] for g in groups if str(g).strip()})
    for marker in (EVERYONE, ADMINS):
        if marker in cleaned:
            return [marker]
    return cleaned


def may_use(user, tool: McpRemoteTool) -> bool:
    """Darf dieses Konto das Werkzeug nutzen? Nur eingeschaltet, und nur mit der Gruppe."""
    if not tool.enabled or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return False
    if getattr(user, "is_staff", False):
        return True
    groups = set(tool.groups or [])
    if EVERYONE in groups:
        return True
    return bool(groups - {ADMINS}) and bool(user_groups(user) & groups)


def exposed_name(connection: Connection, tool: McpRemoteTool) -> str:
    return f"{prefix_of(connection)}{SEPARATOR}{tool.name}"


def usable_tools(user, *, writes: bool, direct_only: bool) -> list[tuple[Connection, McpRemoteTool]]:
    """
    Die fremden Werkzeuge, die dieses Konto nutzen darf. `writes=False`: nur lesende.
    `direct_only`: aendernde nur, wenn sie ohne Rueckfrage laufen duerfen (Durchreichen ueber `/mcp`).
    """
    found = []
    tools = McpRemoteTool.objects.filter(enabled=True, connection__kind=KIND).select_related("connection")
    for tool in tools:
        if tool.writes and (not writes or (direct_only and not tool.direct)):
            continue
        if prefix_of(tool.connection) and may_use(user, tool):
            found.append((tool.connection, tool))
    return found


def find_exposed(name: str) -> tuple[Connection, McpRemoteTool] | None:
    prefix, sep, tool_name = (name or "").partition(SEPARATOR)
    if not sep or not prefix or not tool_name:
        return None
    for connection in Connection.objects.filter(kind=KIND):
        if prefix_of(connection) == prefix:
            tool = McpRemoteTool.objects.filter(connection=connection, name=tool_name).first()
            return (connection, tool) if tool else None
    return None


# --- Aufrufen ------------------------------------------------------------------------------------


def _log(user, connection, tool_name, *, via, ok, started, error="") -> None:
    try:
        McpCall.objects.create(
            user=user if getattr(user, "pk", None) else None, username=getattr(user, "username", "")[:150],
            connection=connection, connection_label=(connection.label if connection else "")[:100],
            tool=tool_name[:128], via=via[:40], ok=ok, duration_ms=int((time.monotonic() - started) * 1000),
            error=error[:40],
        )
        newest = McpCall.objects.order_by("-id").values_list("id", flat=True).first() or 0
        if newest % 100 == 0:
            McpCall.objects.filter(id__lte=newest - KEEP_CALLS).delete()
    except Exception:  # noqa: BLE001 - das Protokoll darf den Aufruf nie kosten
        log.exception("Protokoll eines MCP-Aufrufs nicht geschrieben")


def sanitize_result(value: dict) -> dict:
    """
    Die Antwort eines fremden Werkzeugs als **Daten**: nur Text und strukturierte Daten, gekuerzt.
    Bilder, Audio, Links auf Ressourcen fallen weg - mit einem Hinweis, dass etwas fehlt.
    """
    budget = RESULT_MAX
    content = []
    dropped = set()
    for item in value.get("content") if isinstance(value.get("content"), list) else []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "text" and isinstance(item.get("text"), str):
            text = item["text"][:budget]
            budget -= len(text)
            content.append({"type": "text", "text": text})
            if budget <= 0:
                break
        else:
            dropped.add(str(item.get("type") or "?")[:20])
    if dropped:
        content.append({"type": "text", "text": tr("[Ausgelassen: Inhalte vom Typ {kinds}]", kinds=", ".join(sorted(dropped)))})
    result = {"content": content, "isError": value.get("isError") is True}
    structured = value.get("structuredContent")
    if isinstance(structured, dict):
        try:
            if len(json.dumps(structured)) <= budget:
                result["structuredContent"] = structured
        except (TypeError, ValueError):
            pass
    return result


def call(user, connection: Connection, tool: McpRemoteTool, arguments: dict, *, via: str,
         confirmed: bool = False) -> dict:
    """
    Ein fremdes Werkzeug aufrufen - nur, wenn es freigegeben ist und das Konto es darf.

    Ein aenderndes Werkzeug laeuft nur mit `direct` oder `confirmed=True` (ein Mensch hat im Chat
    bestaetigt, KI 0.4). Gescheitert oder abgelehnt: `McpCallRefused` mit einem Satz ohne Interna.
    """
    started = time.monotonic()
    if connection.kind != KIND or tool.connection_id != connection.pk or not may_use(user, tool):
        _log(user, connection, tool.name, via=via, ok=False, started=started, error="denied")
        raise McpCallRefused(tr("Dieses Werkzeug ist für dich nicht freigegeben."), "denied")
    if tool.writes and not (tool.direct or confirmed):
        _log(user, connection, tool.name, via=via, ok=False, started=started, error="needs_confirmation")
        raise McpCallRefused(tr("Dieses Werkzeug ändert Daten und läuft nur nach Bestätigung."), "needs_confirmation")
    if not isinstance(arguments, dict):
        raise McpCallRefused(tr("Die Argumente müssen ein Objekt sein."), "invalid")
    try:
        with client.Session(target(connection), purpose=f"{client.PURPOSE}") as session:
            value = session.call_tool(tool.name, arguments)
    except client.McpError as error:
        _log(user, connection, tool.name, via=via, ok=False, started=started, error="remote_error")
        raise McpCallRefused(f"{connection.label}: {error}", "remote_error") from error
    except OutboundError as error:
        _log(user, connection, tool.name, via=via, ok=False, started=started, error="unreachable")
        raise McpCallRefused(f"{connection.label}: {error}", "unreachable") from error
    result = sanitize_result(value)
    _log(user, connection, tool.name, via=via, ok=not result["isError"], started=started,
         error="tool_error" if result["isError"] else "")
    return result


# --- Vorschlaege der Module ----------------------------------------------------------------------


def suggestions() -> list[dict]:
    """Was eingeschaltete Module vorschlagen - ohne Geheimnis, ohne schon Uebernommenes."""
    adopted = {str(options(c).get("_source") or "") for c in Connection.objects.filter(kind=KIND)}
    found = []
    for source in list(MCP_SOURCES.values()):
        if not is_enabled(source.module):
            continue
        try:
            items = list(source.suggest() or [])
        except Exception:  # noqa: BLE001 - eine Quelle, die scheitert, haelt die Seite nicht auf
            log.exception("Vorschlaege von %s", source.name)
            continue
        for item in items:
            if not isinstance(item, dict) or not item.get("id") or not item.get("url"):
                continue
            key = f"{source.name}:{item['id']}"
            if key in adopted:
                continue
            found.append({
                "source": source.name, "id": str(item["id"])[:100], "module": source.module,
                "label": plain(item.get("label"), 100) or str(item["id"])[:100],
                "url": str(item.get("url"))[:300], "auth": item.get("auth") or "bearer",
                "has_secret": bool(item.get("secret")),
            })
    return found


def adopt(source_name: str, item_id: str, user) -> Connection:
    """Einen Vorschlag uebernehmen - als Verbindung, deren Werkzeuge alle aus sind."""
    source = MCP_SOURCES.get(source_name)
    if source is None or not is_enabled(source.module):
        raise ValueError(tr("Diesen Vorschlag gibt es nicht mehr."))
    item = next((i for i in (source.suggest() or []) if isinstance(i, dict) and str(i.get("id")) == item_id), None)
    if item is None:
        raise ValueError(tr("Diesen Vorschlag gibt es nicht mehr."))
    from .connections import check_url

    connection = Connection(kind=KIND, created_by=user, label=(plain(item.get("label"), 100) or item_id)[:100])
    connection.url = check_url(str(item.get("url") or ""))
    connection.secret = str(item.get("secret") or "")
    connection.options = {
        "auth": item.get("auth") or ("bearer" if connection.secret else "none"),
        "transport": item.get("transport") or "http",
        "header": item.get("header") or "", "user": item.get("user") or "",
        "prefix": item.get("prefix") or "", "allow_private": item.get("allow_private") is True,
    }
    clean(connection)
    connection.options = {**connection.options, "_source": f"{source_name}:{item_id}"}
    connection.save()
    return connection
