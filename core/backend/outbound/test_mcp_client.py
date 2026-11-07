"""Der MCP-Client (Core 1.3.6) gegen einen nachgebauten MCP-Server - ohne Netz."""

import json

import httpx
import pytest

from core.backend.outbound import client as client_module
from core.backend.outbound import mcp
from core.backend.platform.models import OutboundCall

TOOLS = [
    {"name": "suchen", "title": "Suchen", "description": "Sucht Seiten.", "inputSchema": {"type": "object"},
     "annotations": {"readOnlyHint": True}},
    {"name": "anlegen", "description": "Legt einen Entwurf an.", "inputSchema": {"type": "object"},
     "annotations": {"readOnlyHint": False, "destructiveHint": False}},
    {"name": "ohne_hinweis", "description": "Sagt nichts dazu."},
]


class FakeMcpServer:
    """
    Ein kleiner MCP-Server als `httpx.MockTransport`: Streamable HTTP (JSON oder SSE als Antwort)
    oder der alte Transport mit SSE-Strom. Merkt sich jede Anfrage.
    """

    def __init__(self, *, tools=None, token="geheim", sse_answer=False, legacy=False, session="s-1",
                 version="2025-06-18", result=None):
        self.tools = TOOLS if tools is None else tools
        self.token, self.sse_answer, self.legacy, self.session, self.version = token, sse_answer, legacy, session, version
        self.result = result
        self.requests: list[httpx.Request] = []
        self.calls: list[dict] = []
        self.queue: list[dict] = []

    def install(self, monkeypatch):
        monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(self.handle))
        return self

    def answer(self, message):
        method, mid, params = message.get("method"), message.get("id"), message.get("params") or {}
        if method == "initialize":
            value = {"protocolVersion": self.version, "capabilities": {"tools": {}},
                     "serverInfo": {"name": "probe-mcp", "version": "1.0"}}
        elif method == "tools/list":
            value = {"tools": self.tools}
        elif method == "tools/call":
            self.calls.append(params)
            value = self.result or {"content": [{"type": "text", "text": f"Ergebnis von {params.get('name')}"}],
                                    "isError": False}
        else:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": "unbekannt"}}
        return {"jsonrpc": "2.0", "id": mid, "result": value}

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.token and request.headers.get("authorization") != f"Bearer {self.token}":
            return httpx.Response(401)
        if self.legacy:
            return self.handle_legacy(request)
        message = json.loads(request.content)
        if message.get("method") != "initialize" and self.session and request.headers.get("mcp-session-id") != self.session:
            return httpx.Response(400, json={"error": "ohne Sitzung"})
        if "id" not in message:
            return httpx.Response(202)
        answer = self.answer(message)
        headers = {"Mcp-Session-Id": self.session} if self.session and message.get("method") == "initialize" else {}
        if self.sse_answer:
            body = f": ping\n\nevent: message\ndata: {json.dumps({'jsonrpc': '2.0', 'method': 'notifications/progress'})}\n\n"
            body += f"event: message\ndata: {json.dumps(answer)}\n\n"
            return httpx.Response(200, content=body.encode(), headers={**headers, "Content-Type": "text/event-stream"})
        return httpx.Response(200, json=answer, headers=headers)

    def handle_legacy(self, request):
        if request.method == "GET":
            def events():
                yield b"event: endpoint\ndata: /messages?session=abc\n\n"
                while self.queue:
                    yield f"event: message\ndata: {json.dumps(self.queue.pop(0))}\n\n".encode()

            return httpx.Response(200, content=events(), headers={"Content-Type": "text/event-stream"})
        message = json.loads(request.content)
        if "id" in message:
            self.queue.append(self.answer(message))
        return httpx.Response(202)


def target(**extra):
    return mcp.Target(url="https://mcp.example/mcp", headers={"Authorization": "Bearer geheim"}, **extra)


def test_aushandeln_sitzung_und_werkzeuge(db, monkeypatch):
    server = FakeMcpServer().install(monkeypatch)
    with mcp.Session(target()) as session:
        tools = session.list_tools()
        assert session.protocol == "2025-06-18" and session.session_id == "s-1"
        assert session.server == {"name": "probe-mcp", "version": "1.0"}
    assert [t["name"] for t in tools] == ["suchen", "anlegen", "ohne_hinweis"]
    first, initialized, listing = server.requests
    assert json.loads(first.content)["params"]["protocolVersion"] == "2025-06-18"
    assert "MCP-Protocol-Version" not in first.headers
    assert initialized.headers["mcp-protocol-version"] == "2025-06-18"
    assert listing.headers["mcp-session-id"] == "s-1"
    assert listing.headers[mcp.HOP_HEADER] == "1"
    assert "text/event-stream" in listing.headers["accept"]
    # Ins Protokoll der Abrufe - ohne Inhalt und Kopfzeilen.
    rows = OutboundCall.objects.filter(purpose=mcp.PURPOSE)
    assert rows.count() == 3 and all("geheim" not in r.path + r.error for r in rows)


def test_antwort_als_sse_strom(db, monkeypatch):
    FakeMcpServer(sse_answer=True).install(monkeypatch)
    with mcp.Session(target()) as session:
        assert session.call_tool("suchen", {})["content"][0]["text"] == "Ergebnis von suchen"


def test_alter_transport_mit_sse(db, monkeypatch):
    server = FakeMcpServer(legacy=True, session=None).install(monkeypatch)
    with mcp.Session(target(transport="sse")) as session:
        assert len(session.list_tools()) == 3
    posts = [r for r in server.requests if r.method == "POST"]
    assert posts and all(str(r.url) == "https://mcp.example/messages?session=abc" for r in posts)


def test_alter_transport_endpunkt_nur_auf_demselben_host(db, monkeypatch):
    def handler(request):
        return httpx.Response(200, content=b"event: endpoint\ndata: https://boese.example/x\n\n",
                              headers={"Content-Type": "text/event-stream"})

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(handler))
    with pytest.raises(mcp.McpError, match="anderen Host"):
        mcp.Session(target(transport="sse")).initialize()


def test_falscher_zugang_und_weiterleitung(db, monkeypatch):
    FakeMcpServer(token="anders").install(monkeypatch)
    with pytest.raises(mcp.McpError, match="lehnt den Zugang ab"):
        mcp.Session(target()).initialize()

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(
        lambda r: httpx.Response(302, headers={"Location": "https://anders.example/mcp"})))
    with pytest.raises(mcp.McpError, match="leitet weiter"):
        mcp.Session(target()).initialize()


def test_zu_grosse_antwort_wird_abgebrochen(db, monkeypatch):
    monkeypatch.setattr(mcp, "MAX_BYTES", 1000)

    def handler(request):
        return httpx.Response(200, content=b"x" * 5000, headers={"Content-Type": "application/json"})

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(handler))
    with pytest.raises(mcp.McpError, match="zu groß"):
        mcp.Session(target()).initialize()


def test_gesamtfrist(db, monkeypatch):
    FakeMcpServer().install(monkeypatch)
    session = mcp.Session(target(), deadline=-1)
    with pytest.raises(mcp.McpError, match="nicht rechtzeitig"):
        session.initialize()


def test_unbekannte_protokollversion(db, monkeypatch):
    FakeMcpServer(version="1999-01-01").install(monkeypatch)
    with pytest.raises(mcp.McpError, match="Protokollversion"):
        mcp.Session(target()).initialize()


def test_fehlerantwort_ohne_interna_des_clients(db, monkeypatch):
    server = FakeMcpServer().install(monkeypatch)
    with mcp.Session(target()) as session:
        server.answer = lambda message: {"jsonrpc": "2.0", "id": message.get("id"),
                                         "error": {"code": -32602, "message": "x" * 1000}}
        with pytest.raises(mcp.McpError) as caught:
            session.call_tool("suchen", {})
    assert "-32602" in str(caught.value) and len(str(caught.value)) < 300


def test_demo_schickt_nichts_hinaus(db, monkeypatch, settings):
    server = FakeMcpServer().install(monkeypatch)
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    with pytest.raises(client_module.DemoBlocked):
        mcp.Session(target()).initialize()
    assert server.requests == []


def test_private_ziele_nur_wenn_erlaubt(db, monkeypatch):
    """Ohne Erlaubnis gilt `check_public` - hier mit echtem Transport und einer Adresse im eigenen Netz."""
    monkeypatch.setattr(client_module, "_transport", None)
    monkeypatch.delenv("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", raising=False)
    with pytest.raises(client_module.PrivateTarget):
        mcp.Session(mcp.Target(url="http://127.0.0.1:9/mcp")).initialize()


def test_sse_parser():
    chunks = [b"event: a\nda", b"ta: 1\ndata: 2\n\n: kommentar\n", b"data: x\r\n\r\n"]
    assert list(mcp.sse_events(chunks)) == [("a", "1\n2"), ("message", "x")]
