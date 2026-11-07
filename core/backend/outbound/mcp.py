"""
Ein Client fuer fremde MCP-Server (Core 1.3.6) - JSON-RPC 2.0 ueber HTTP, auf dem Weg nach aussen.

Zwei Transporte nach der MCP-Spezifikation:

- `http` - **Streamable HTTP** (ab 2025-03-26): jede Nachricht ein `POST`; die Antwort kommt als
  `application/json` oder als kurzer Strom `text/event-stream`. Der Server vergibt beim
  `initialize` wahlweise eine Sitzung (`Mcp-Session-Id`), die jede weitere Anfrage mitschickt.
- `sse` - der alte Transport (2024-11-05): ein `GET` oeffnet einen Strom, dessen erstes Ereignis
  `endpoint` sagt, wohin die Nachrichten gehen; die Antworten kommen ueber den Strom.

Was jeder Aufruf mitbringt (Regel „Bausteine nehmen“ - alles ueber `outbound.stream`/`request`):

- **Gesamtfrist** je Sitzung (`DEADLINE`) - ein Server, der tropfenweise sendet, haelt nichts fest.
- **Groessenbegrenzung** (`MAX_BYTES`) - eine riesige Antwort wird abgebrochen, nicht geladen.
- **Keine Weiterleitungen** (`follow_redirects=False`), und der `endpoint` des alten Transports muss
  auf demselben Host liegen.
- **Erlaubte Ziele** wie die uebrigen Abrufe: `public_only=True`, ausser der Admin hat die
  Verbindung ausdruecklich fuer das eigene Netz angelegt. Auf einer Demo-Instanz geht nichts hinaus
  (`DemoBlocked`).
- **Protokoll** jedes HTTP-Aufrufs in `OutboundCall` - ohne Inhalt und Header.

Fehler kommen als `McpError` mit einer Meldung, die man einem Admin zeigen kann - ohne Geheimnis.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx

from core.backend.i18n import tr

from .client import OutboundError, request, stream

#: Neueste zuerst - angeboten wird die erste, angenommen jede, die der Server zuruecksagt.
PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
#: Hoechstens so lange dauert eine Sitzung (Verbinden, Aushandeln, ein Aufruf).
DEADLINE = 30.0
#: Hoechstens so viele Bytes je Antwort.
MAX_BYTES = 2 * 1024 * 1024
#: Hoechstens so viele Seiten `tools/list` und Werkzeuge.
MAX_PAGES = 10
MAX_TOOLS = 500
#: Ein Aufruf, der von der WebSuite selbst kommt. Ihr eigener `/mcp` reicht dann keine fremden
#: Werkzeuge weiter - sonst koennte eine Verbindung auf sich selbst endlos weiterreichen.
HOP_HEADER = "X-Modulstack-Mcp-Hop"
PURPOSE = "core.mcp-client"


class McpError(OutboundError):
    """Ein MCP-Aufruf ist gescheitert - Netz, Zeit, Groesse, Protokoll oder eine Fehlerantwort."""


@dataclass
class Target:
    """Wohin und wie: Adresse, Kopfzeilen des Zugangs, Transport, ob das eigene Netz erlaubt ist."""

    url: str
    headers: dict = field(default_factory=dict)
    transport: str = "http"
    public_only: bool = True


def _timeout(deadline: float) -> httpx.Timeout:
    left = max(1.0, deadline - time.monotonic())
    return httpx.Timeout(left, connect=min(5.0, left))


def _check_status(response: httpx.Response, url: str) -> None:
    status = response.status_code
    host = urlsplit(url).hostname
    if 300 <= status < 400:
        raise McpError(tr("{host} leitet weiter - Weiterleitungen folgt der Client nicht.", host=host), status=status)
    if status in (401, 403):
        raise McpError(tr("{host} lehnt den Zugang ab ({status}).", host=host, status=status), status=status)
    if status >= 400:
        raise McpError(tr("{host} antwortet mit {status}.", host=host, status=status), status=status)


class _Reader:
    """Liest Stuecke einer Antwort - mit Frist und Groessengrenze."""

    def __init__(self, body, deadline: float):
        self.body, self.deadline, self.size = body, deadline, 0

    def chunks(self):
        for chunk in self.body:
            self.size += len(chunk)
            if self.size > MAX_BYTES:
                raise McpError(tr("Die Antwort des MCP-Servers ist zu groß."))
            if time.monotonic() > self.deadline:
                raise McpError(tr("Der MCP-Server antwortet nicht rechtzeitig."))
            yield chunk

    def read(self) -> bytes:
        return b"".join(self.chunks())


def sse_events(chunks):
    """Ereignisse aus einem `text/event-stream`: `(event, data)` - nach der Spezifikation von HTML."""
    buffer = ""
    event, data = "message", []
    for chunk in chunks:
        buffer += chunk.decode("utf-8", errors="replace")
        buffer = buffer.replace("\r\n", "\n").replace("\r", "\n")
        while "\n" in buffer:
            line, buffer = buffer.split("\n", 1)
            if not line:
                if data:
                    yield event, "\n".join(data)
                event, data = "message", []
            elif line.startswith(":"):
                continue
            else:
                name, _, value = line.partition(":")
                value = value[1:] if value.startswith(" ") else value
                if name == "event":
                    event = value or "message"
                elif name == "data":
                    data.append(value)
    if data:
        yield event, "\n".join(data)


def _parse(text: str):
    try:
        return json.loads(text)
    except ValueError as exc:
        raise McpError(tr("Der MCP-Server antwortet nicht mit JSON-RPC.")) from exc


def _answer(message, wanted_id):
    """Die Antwort auf `wanted_id` aus einer Nachricht oder einem Stapel - sonst `None`."""
    for item in message if isinstance(message, list) else [message]:
        if isinstance(item, dict) and item.get("id") == wanted_id and ("result" in item or "error" in item):
            return item
    return None


def _result(answer: dict):
    if "error" in answer:
        error = answer.get("error") if isinstance(answer.get("error"), dict) else {}
        text = str(error.get("message") or "")[:200]
        raise McpError(tr("Der MCP-Server meldet einen Fehler ({code}): {text}", code=error.get("code"), text=text))
    value = answer.get("result")
    if not isinstance(value, dict):
        raise McpError(tr("Der MCP-Server antwortet nicht mit JSON-RPC."))
    return value


class Session:
    """
    Eine Sitzung mit einem MCP-Server: `initialize`, dann Aufrufe, dann `close()`.

        with Session(target) as session:
            tools = session.list_tools()
    """

    def __init__(self, target: Target, *, purpose: str = PURPOSE, deadline: float = DEADLINE):
        self.target = target
        self.purpose = purpose
        self.deadline = time.monotonic() + deadline
        self.session_id: str | None = None
        self.protocol: str | None = None
        self.server: dict = {}
        self._next = 0
        self._stream = None  # alter Transport: (Antwort, Stuecke, Ereignisse)
        self._endpoint = ""

    # --- Ablauf -------------------------------------------------------------

    def __enter__(self):
        self.initialize()
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self) -> None:
        if self._stream is not None:
            try:
                self._stream[1].close()
            except Exception:  # noqa: BLE001 - Aufraeumen darf nie scheitern
                pass
            self._stream = None

    def initialize(self) -> dict:
        if self.target.transport == "sse":
            self._open_stream()
        value = self._call("initialize", {
            "protocolVersion": PROTOCOL_VERSIONS[0],
            "capabilities": {},
            "clientInfo": {"name": "modulstack", "version": _version()},
        })
        version = value.get("protocolVersion")
        if version not in PROTOCOL_VERSIONS:
            raise McpError(tr("Der MCP-Server spricht eine unbekannte Protokollversion ({version}).",
                              version=str(version)[:20]))
        self.protocol = version
        info = value.get("serverInfo") if isinstance(value.get("serverInfo"), dict) else {}
        self.server = {"name": str(info.get("name") or "")[:100], "version": str(info.get("version") or "")[:40]}
        self._notify("notifications/initialized")
        return value

    def list_tools(self) -> list[dict]:
        tools: list[dict] = []
        cursor = None
        for _ in range(MAX_PAGES):
            value = self._call("tools/list", {"cursor": cursor} if cursor else {})
            page = value.get("tools")
            if not isinstance(page, list):
                raise McpError(tr("Der MCP-Server liefert keine Werkzeugliste."))
            tools += [t for t in page if isinstance(t, dict) and isinstance(t.get("name"), str)]
            cursor = value.get("nextCursor")
            if not cursor or len(tools) >= MAX_TOOLS:
                break
        return tools[:MAX_TOOLS]

    def call_tool(self, name: str, arguments: dict) -> dict:
        return self._call("tools/call", {"name": name, "arguments": arguments})

    # --- Nachrichten --------------------------------------------------------

    def _headers(self) -> dict:
        headers = {**self.target.headers, HOP_HEADER: "1", "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        if self.protocol:
            headers["MCP-Protocol-Version"] = self.protocol
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        return headers

    def _call(self, method: str, params: dict) -> dict:
        self._next += 1
        message = {"jsonrpc": "2.0", "id": self._next, "method": method, "params": params}
        if self.target.transport == "sse":
            return _result(self._send_sse(message, self._next))
        return _result(self._send_http(message, self._next))

    def _notify(self, method: str) -> None:
        message = {"jsonrpc": "2.0", "method": method}
        if self.target.transport == "sse":
            self._post_sse(message)
        else:
            self._send_http(message, None)

    def _send_http(self, message: dict, wanted_id) -> dict | None:
        if time.monotonic() > self.deadline:
            raise McpError(tr("Der MCP-Server antwortet nicht rechtzeitig."))
        response, body = stream(
            "POST", self.target.url, purpose=self.purpose, public_only=self.target.public_only,
            timeout=_timeout(self.deadline), chunk_size=None, headers=self._headers(),
            content=json.dumps(message).encode(),
        )
        try:
            _check_status(response, self.target.url)
            if message.get("method") == "initialize":
                self.session_id = (response.headers.get("mcp-session-id") or "")[:200] or None
            if wanted_id is None:
                return None
            reader = _Reader(body, self.deadline)
            kind = response.headers.get("content-type", "").split(";")[0].strip().lower()
            if kind == "text/event-stream":
                for _event, data in sse_events(reader.chunks()):
                    answer = _answer(_parse(data), wanted_id)
                    if answer is not None:
                        return answer
                raise McpError(tr("Der MCP-Server beendet den Strom ohne Antwort."))
            answer = _answer(_parse(reader.read().decode("utf-8", errors="replace")), wanted_id)
            if answer is None:
                raise McpError(tr("Der MCP-Server antwortet nicht mit JSON-RPC."))
            return answer
        finally:
            body.close()

    # --- alter Transport (HTTP mit SSE) ------------------------------------

    def _open_stream(self) -> None:
        response, body = stream(
            "GET", self.target.url, purpose=self.purpose, public_only=self.target.public_only,
            timeout=_timeout(self.deadline), chunk_size=None,
            headers={**self.target.headers, HOP_HEADER: "1", "Accept": "text/event-stream"},
        )
        try:
            _check_status(response, self.target.url)
            events = sse_events(_Reader(body, self.deadline).chunks())
            for event, data in events:
                if event == "endpoint":
                    self._endpoint = self._same_host(data.strip())
                    self._stream = (response, body, events)
                    return
            raise McpError(tr("Der MCP-Server nennt keinen Endpunkt."))
        except BaseException:
            body.close()
            raise

    def _same_host(self, endpoint: str) -> str:
        """Der Endpunkt des alten Transports - nur auf demselben Host und Port."""
        full = urljoin(self.target.url, endpoint)
        a, b = urlsplit(self.target.url), urlsplit(full)
        if (a.scheme, a.hostname, a.port) != (b.scheme, b.hostname, b.port):
            raise McpError(tr("Der MCP-Server nennt einen Endpunkt auf einem anderen Host."))
        return full

    def _post_sse(self, message: dict) -> None:
        if time.monotonic() > self.deadline:
            raise McpError(tr("Der MCP-Server antwortet nicht rechtzeitig."))
        response = request(
            "POST", self._endpoint, purpose=self.purpose, public_only=self.target.public_only, retry=False,
            raise_for_status=False, timeout=_timeout(self.deadline), headers=self._headers(),
            content=json.dumps(message).encode(),
        )
        _check_status(response, self._endpoint)

    def _send_sse(self, message: dict, wanted_id) -> dict:
        self._post_sse(message)
        for event, data in self._stream[2]:
            if event != "message":
                continue
            answer = _answer(_parse(data), wanted_id)
            if answer is not None:
                return answer
        raise McpError(tr("Der MCP-Server beendet den Strom ohne Antwort."))


def _version() -> str:
    from core.backend.registry.activation import core_version

    return core_version()
