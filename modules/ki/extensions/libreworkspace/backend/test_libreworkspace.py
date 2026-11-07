"""KI von Libre Workspace: Zugang je Konto ueber die Erweiterung auf dem Server - alles nachgebaut, ohne Netz."""

import json
from urllib.parse import parse_qs

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection, OidcIdentity
from . import provider

PASSWORD = "geheim-2026-x"
EXT_KEY = "lwms_test"
MASTER = "sk-master-lw"
OWN = "sk-eigene-verbindung"
ISSUER = "https://portal.example/openid"


class Welt:
    """Die Erweiterung auf dem Server von Libre Workspace und dahinter das KI-Gateway."""

    def __init__(self):
        self.tiers = {"7": "pro"}
        self.ext_status = 200
        self.ext_requests: list[httpx.Request] = []
        self.chats: list[tuple[str, dict]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "127.0.0.1":
            return self.extension(request)
        return self.gateway(request)

    def extension(self, request):
        self.ext_requests.append(request)
        if request.headers.get("Authorization") != f"Bearer {EXT_KEY}":
            return httpx.Response(401, json={"detail": "Falscher Schlüssel."})
        if request.url.path != "/api/v2/ai/credentials/":
            return httpx.Response(404)
        if self.ext_status != 200:
            return httpx.Response(self.ext_status)
        sub = parse_qs(request.url.query.decode()).get("sub", [""])[0]
        tier = self.tiers.get(sub)
        if not tier:
            return httpx.Response(404, json={"error": {"code": "no_ai_access"}})
        return httpx.Response(200, json={"base_url": "https://ai.example/v1", "api_key": MASTER,
                                         "tier": tier, "user": "anna"})

    def gateway(self, request):
        key = request.headers.get("authorization")
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "llama3"}]})
        if request.url.path.endswith("/chat/completions"):
            self.chats.append((key, json.loads(request.content)))
            body = b'data: {"choices":[{"delta":{"content":"Hallo"}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def umgebung(settings, tmp_path, monkeypatch):
    from django.core.cache import cache

    settings.DATA_DIR = tmp_path
    settings.MODULSTACK_OIDC = {**settings.MODULSTACK_OIDC, "ISSUER": ISSUER}
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", EXT_KEY)
    monkeypatch.setattr(outbound, "BACKOFF", (0, 0))
    cache.clear()
    provider.forget()
    yield
    provider.forget()


@pytest.fixture
def welt(monkeypatch, db):
    w = Welt()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(w.handler))
    return w


def konto(username="anna", *, sub="7", staff=True):
    user = get_user_model().objects.create_user(username, password=PASSWORD, is_staff=staff)
    if sub:
        OidcIdentity.objects.create(user=user, issuer=ISSUER, subject=sub)
    return user


def angemeldet(user) -> Client:
    client = Client()
    assert client.login(username=user.username, password=PASSWORD)
    return client


def waehlen(connection_id: str) -> None:
    """Die Verbindung in den Einstellungen der KI - ueber die App-Registry, aus der KI nur `public/`."""
    apps.get_model("ki", "KiSettings").objects.update_or_create(pk=1, defaults={"connection_id": connection_id})


def eigene_verbindung(*, gewaehlt: bool) -> Connection:
    connection = Connection.objects.create(kind="ki", label="Eigene", url="https://eigen.example/v1", secret=OWN)
    waehlen(str(connection.pk) if gewaehlt else "")
    return connection


def aktiv(user) -> str | None:
    """Welcher Anbieter fuer das Konto gilt - so, wie die Einstellungen der KI es zeigen."""
    active = angemeldet(user).get("/api/ki/settings").json()["active"]
    return active and active["provider"]


def test_zugang_je_konto_kurz_zwischengespeichert(welt):
    anna = konto()
    access = provider.resolve(anna)
    assert (access.base_url, access.api_key, access.detail, access.user) == ("https://ai.example/v1", MASTER, "pro", "anna")
    assert access.source == f"libreworkspace:{anna.pk}"
    assert [parse_qs(r.url.query.decode()) for r in welt.ext_requests] == [{"sub": ["7"]}]
    assert aktiv(anna) == "libreworkspace"
    assert len(welt.ext_requests) == 1  # aus dem Speicher
    provider.forget(anna)
    provider.resolve(anna)
    assert len(welt.ext_requests) == 2


def test_ohne_anmeldung_ueber_libre_workspace_nichts(welt, settings):
    assert aktiv(konto("lokal", sub="")) is None
    fremd = konto("fremd", sub="")
    OidcIdentity.objects.create(user=fremd, issuer="https://anderer.example", subject="7")
    assert aktiv(fremd) is None
    assert welt.ext_requests == []


def test_stufe_none_und_libre_workspace_weg(welt):
    ohne = konto("ohne", sub="8")
    assert aktiv(ohne) is None
    assert angemeldet(ohne).post("/api/ki/chat", data='{"text": "Hallo"}', content_type="application/json").status_code == 409
    welt.ext_status = 500
    assert aktiv(konto("anna")) is None  # geloggt, kein Fehler fuer den Chat


def test_reihenfolge_gewaehlt_dann_libre_workspace_dann_die_einzige(welt):
    anna = konto()
    connection = eigene_verbindung(gewaehlt=False)
    assert aktiv(anna) == "libreworkspace"
    waehlen(str(connection.pk))
    assert aktiv(anna) == "connection"
    waehlen("")
    assert aktiv(konto("ohne", sub="8")) == "only_connection"  # ohne Stufe: die einzige Verbindung


def test_chat_ueber_libre_workspace_schluessel_bleibt_am_server(welt):
    anna = angemeldet(konto())
    response = anna.post("/api/ki/chat", data='{"text": "Hallo"}', content_type="application/json")
    assert response.status_code == 200
    raw = b"".join(response.streaming_content).decode()
    assert "Hallo" in raw and MASTER not in raw
    key, body = welt.chats[0]
    assert key == f"Bearer {MASTER}" and body["user"] == "anna"
    for path in ("/api/ki/status", "/api/ki/settings", "/api/ki/models"):
        assert MASTER not in anna.get(path).content.decode(), path


def test_einstellungen_zeigen_den_anbieter(welt):
    anna = angemeldet(konto())
    active = anna.get("/api/ki/settings").json()["active"]
    assert active == {"provider": "libreworkspace", "label": "Libre Workspace", "detail": "pro"}
    connection = eigene_verbindung(gewaehlt=False)
    saved = anna.put("/api/ki/settings", data=json.dumps({"connection_id": str(connection.pk)}),
                     content_type="application/json").json()
    assert saved["active"] == {"provider": "connection", "label": "Verbindung", "detail": "Eigene"}
    Connection.objects.all().delete()
    assert angemeldet(konto("ohne", sub="8")).get("/api/ki/settings").json()["active"] is None


def test_aus_heisst_aus(welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    anna = konto()
    assert aktiv(anna) == "libreworkspace"  # jetzt auch im Speicher
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"ki.libreworkspace"})))
    welt.ext_requests.clear()
    assert aktiv(anna) is None
    assert angemeldet(anna).get("/api/ki/status").json()["ready"] is False
    assert welt.ext_requests == []  # nicht einmal gefragt
