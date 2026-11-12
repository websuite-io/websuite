"""Agenten ueber n8n (KI 1.1): der Webhook in n8n nachgebaut - ohne Netz."""

import json

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry.rights import read_rights, write_rights

from . import agent

PASSWORD = "geheim-2026-x"
TOKEN = "n8n-token-geheim"
URL = "https://n8n.example/webhook/agent-erp"


class N8n:
    """Ein Webhook mit „Header Auth“ und „Respond to Webhook“ - merkt sich jede Anfrage."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.answer: object = {"output": "Es sind drei Rechnungen offen."}
        self.status = 200
        self.raw: bytes | None = None
        self.timeout = False
        #: Streaming: diese Ereignisse als Zeilen, in Stuecken quer durch die Zeilen geschickt.
        self.events: list[dict] | None = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.timeout:
            raise httpx.ReadTimeout("zu langsam", request=request)
        if request.headers.get("authorization") != f"Bearer {TOKEN}":
            return httpx.Response(403, text="Authorization data is wrong! /internal/secret")
        if self.status != 200:
            return httpx.Response(self.status, text="Workflow error at /home/node/.n8n")
        if self.events is not None:
            raw = b"".join(json.dumps(e).encode() + b"\n" for e in self.events)
            # Wie n8n: `application/json`, chunked - die Stuecke schneiden mitten durch die Zeilen.
            return httpx.Response(200, stream=Stuecke([raw[i:i + 37] for i in range(0, len(raw), 37)]),
                                  headers={"content-type": "application/json; charset=utf-8"})
        if self.raw is not None:
            return httpx.Response(200, content=self.raw)
        return httpx.Response(200, json=self.answer)

    def body(self, index=-1) -> dict:
        return json.loads(self.requests[index].content)


class Stuecke(httpx.SyncByteStream):
    def __init__(self, parts):
        self.parts = parts

    def __iter__(self):
        yield from self.parts


def ereignis(kind, content=None, node="a", name="AI Agent"):
    """Ein Ereignis, wie n8n 2.44.5 es schickt (mitgeschnitten am 11.11.2026)."""
    event = {"type": kind, "metadata": {"nodeId": node, "nodeName": name, "itemIndex": 0, "runIndex": 0}}
    if content is not None:
        event["content"] = content
    return event


@pytest.fixture(autouse=True)
def umgebung(settings, tmp_path, monkeypatch):
    from django.core.cache import cache

    settings.DATA_DIR = tmp_path
    cache.clear()


@pytest.fixture
def n8n(monkeypatch, db):
    fake = N8n()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


def agent_anlegen(*, groups="*", url=URL, label="ERP-Assistent") -> Connection:
    connection = Connection(kind=agent.KIND, label=label, url=url, secret=TOKEN,
                            options={"description": "Fragen zu Rechnungen", "groups": groups})
    agent.clean(connection)
    connection.save()
    return connection


def konto(username, *, staff=False, groups=(), right=True) -> Client:
    user = get_user_model().objects.create_user(username, password=PASSWORD, is_staff=staff)
    for name in groups:
        user.groups.add(Group.objects.get_or_create(name=name)[0])
    if right and not staff:
        from django.conf import settings

        rights = read_rights(settings.DATA_DIR)
        users = {**rights.get("users", {}), username: ["ki.chat"]}
        write_rights(settings.DATA_DIR, {**rights, "users": users})
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def fragen(client, model, text="Welche Rechnungen sind offen?", **extra):
    return client.post("/api/ki/chat", data=json.dumps({"text": text, "model": model, **extra}),
                       content_type="application/json")


def gelesen(response) -> str:
    raw = b"".join(response.streaming_content).decode()
    events = [json.loads(b[6:]) for b in raw.split("\n\n") if b.startswith("data: {")]
    return "".join(e["delta"] for e in events if e.get("type") == "text-delta")


def model_id(connection) -> str:
    return f"agent:{connection.pk}"


# --- Antwort ----------------------------------------------------------------------------------


def test_agent_antwortet_ohne_verbindung_ki(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    assert chefin.get("/api/ki/status").json()["ready"] is True
    response = fragen(chefin, model_id(erp))
    assert response.status_code == 200
    assert gelesen(response) == "Es sind drei Rechnungen offen."
    request = n8n.requests[0]
    assert request.method == "POST" and request.url == URL
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    conversation = apps.get_model("ki", "Conversation").objects.get()
    assert conversation.model == model_id(erp)
    assert [m.role for m in conversation.messages.all()] == ["user", "assistant"]


def test_nur_felder_der_erlaubnisliste(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    gelesen(fragen(chefin, model_id(erp), "Erste Frage", tenantId="fremd", groups=["admin"]))
    conversation = apps.get_model("ki", "Conversation").objects.get()
    gelesen(fragen(chefin, model_id(erp), "Zweite Frage", conversation_id=str(conversation.id)))
    body = n8n.body()
    assert set(body) == {"action", "sessionId", "chatInput", "history", "metadata"}
    assert body["sessionId"] == str(conversation.id) and body["chatInput"] == "Zweite Frage"
    assert body["history"] == [{"role": "user", "content": "Erste Frage"},
                               {"role": "assistant", "content": "Es sind drei Rechnungen offen."}]
    assert set(body["metadata"]) == {"requestId", "agentId", "user"}
    assert body["metadata"]["agentId"] == str(erp.pk)
    assert set(body["metadata"]["user"]) == {"id", "language"}
    sent = json.dumps(body)
    assert "fremd" not in sent and "chefin" not in sent  # nichts aus dem Rumpf, kein Name


def test_liste_mit_einem_eintrag_und_token(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    n8n.answer = [{"output": "Aus der Liste.", "tokens": 321}]
    assert gelesen(fragen(chefin, model_id(erp))) == "Aus der Liste."
    assert apps.get_model("ki", "KiUsage").objects.get().tokens == 321


@pytest.mark.parametrize("answer", [{"text": "falsches Feld"}, {"output": ""}, [{"output": "a"}, {"output": "b"}], "nur Text"])
def test_unlesbare_antwort_laesst_nichts_stehen(n8n, answer):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    n8n.answer = answer
    response = fragen(chefin, model_id(erp))
    assert response.status_code == 424
    assert response.json()["detail"] == "Der Agent hat keine lesbare Antwort geschickt."
    assert not apps.get_model("ki", "Message").objects.exists()
    assert not apps.get_model("ki", "Conversation").objects.exists()


def test_kein_json(n8n):
    n8n.raw = b"<html>Workflow was started</html>"
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424 and "lesbare" in response.json()["detail"]


def test_zu_lange_antwort(n8n):
    n8n.raw = json.dumps({"output": "x" * (agent.MAX_BYTES + 10)}).encode()
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424 and "zu lang" in response.json()["detail"]


@pytest.mark.parametrize("status, expected", [(401, "lehnt den Zugang ab"), (500, "antwortet mit 500")])
def test_fehler_von_n8n_ohne_interna(n8n, status, expected):
    n8n.status = status
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424
    detail = response.json()["detail"]
    assert expected in detail
    assert "/home/node" not in detail and "n8n.example" not in detail and TOKEN not in detail


def test_falsches_token(n8n):
    erp = agent_anlegen()
    erp.secret = "anderes-token"
    erp.save()
    response = fragen(konto("chefin", staff=True), model_id(erp))
    assert response.status_code == 424 and "Token" in response.json()["detail"]


def test_zeitueberschreitung(n8n):
    n8n.timeout = True
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424
    assert not apps.get_model("ki", "Message").objects.exists()


def test_wiederholen_nach_fehler_ohne_doppelte_frage(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    n8n.status = 500
    assert fragen(chefin, model_id(erp)).status_code == 424
    n8n.status = 200
    assert gelesen(fragen(chefin, model_id(erp))) == "Es sind drei Rechnungen offen."
    assert apps.get_model("ki", "Message").objects.filter(role="user").count() == 1


# --- Rechte -----------------------------------------------------------------------------------


def test_nur_die_gruppen_sehen_den_agenten(n8n):
    erp = agent_anlegen(groups="Vertrieb, Buchhaltung")
    anna = konto("anna", groups=["Vertrieb"])
    bernd = konto("bernd", groups=["Lager"])
    assert [a["id"] for a in anna.get("/api/ki/models").json()["agents"]] == [model_id(erp)]
    assert bernd.get("/api/ki/models").status_code == 409  # keine Verbindung ki, kein Agent
    assert bernd.get("/api/ki/status").json()["ready"] is False
    assert fragen(bernd, model_id(erp)).status_code == 403
    assert len(n8n.requests) == 0
    assert gelesen(fragen(anna, model_id(erp))) == "Es sind drei Rechnungen offen."


def test_leer_heisst_nur_administratoren(n8n):
    erp = agent_anlegen(groups="")
    anna = konto("anna", groups=["Vertrieb"])
    assert fragen(anna, model_id(erp)).status_code == 403
    assert fragen(konto("chefin", staff=True), model_id(erp)).status_code == 200


def test_ohne_recht_ki_chat_nichts(n8n):
    erp = agent_anlegen()
    ohne = konto("anna", right=False)
    assert ohne.get("/api/ki/models").status_code == 403
    assert fragen(ohne, model_id(erp)).status_code == 403
    assert n8n.requests == []


def test_adresse_und_token_nie_im_browser(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    seen = [chefin.get("/api/ki/models").content, chefin.get("/api/ki/status").content]
    response = fragen(chefin, model_id(erp))
    seen.append(b"".join(response.streaming_content))
    conversation = apps.get_model("ki", "Conversation").objects.get()
    seen.append(chefin.get(f"/api/ki/conversations/{conversation.id}").content)
    n8n.status = 500
    seen.append(fragen(chefin, model_id(erp)).content)
    for content in seen:
        assert b"n8n.example" not in content and TOKEN.encode() not in content


# --- Aus heisst aus, Netz -----------------------------------------------------------------------


def test_aus_heisst_aus(n8n, settings):
    from core.backend.registry.state import ModuleState, write_state

    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    gelesen(fragen(chefin, model_id(erp)))
    conversation = apps.get_model("ki", "Conversation").objects.get()
    n8n.requests.clear()
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"ki.n8n"})))
    assert chefin.get("/api/ki/status").json()["ready"] is False
    assert fragen(chefin, model_id(erp), conversation_id=str(conversation.id)).status_code == 409
    assert n8n.requests == []


def test_metadaten_der_cloud_gesperrt_eigenes_netz_erlaubt(n8n, monkeypatch):
    class Echt(httpx.HTTPTransport):
        """Sieht aus wie das echte Netz - dann prueft `outbound` die Ziele (`check_never`)."""

        def handle_request(self, request):
            return n8n.handler(request)

    monkeypatch.setattr(outbound, "_transport", Echt())
    chefin = konto("chefin", staff=True)
    metadaten = agent_anlegen(url="https://169.254.169.254/latest", label="Metadaten")
    assert fragen(chefin, model_id(metadaten)).status_code == 424
    assert n8n.requests == []
    intern = agent_anlegen(url="https://10.0.0.5/webhook/agent", label="Intern")
    assert gelesen(fragen(chefin, model_id(intern))) == "Es sind drei Rechnungen offen."


# --- Verbindungsart -----------------------------------------------------------------------------


def test_gruppen_werden_geordnet(db):
    erp = agent_anlegen(groups=" Vertrieb,, Buchhaltung ,Vertrieb")
    assert erp.options["groups"] == "Buchhaltung, Vertrieb"
    assert agent_anlegen(groups="Vertrieb, *").options["groups"] == "*"


def test_pruefen_ruft_n8n_nicht_an(n8n):
    result = agent.test_connection(agent_anlegen())
    assert result["ok"] is True and n8n.requests == []
    assert URL not in result["detail"] and TOKEN not in result["detail"]


def test_in_benutzung(n8n):
    chefin = konto("chefin", staff=True)
    erp = agent_anlegen()
    assert agent.in_use(erp) == []
    gelesen(fragen(chefin, model_id(erp)))
    assert agent.in_use(erp) == ["ki.n8n.connection.usedBy"]


# --- Streaming (Webhook „Streaming“, AI Agent „Enable Streaming“) ------------------------------


def stuecke(response) -> list[str]:
    raw = b"".join(response.streaming_content).decode()
    events = [json.loads(b[6:]) for b in raw.split("\n\n") if b.startswith("data: {")]
    return [e["delta"] for e in events if e.get("type") == "text-delta"]


def fehler_im_strom(response) -> list[str]:
    raw = b"".join(response.streaming_content).decode()
    events = [json.loads(b[6:]) for b in raw.split("\n\n") if b.startswith("data: {")]
    return [e["errorText"] for e in events if e.get("type") == "error"]


def test_streaming_stueck_fuer_stueck(n8n):
    chefin = konto("chefin", staff=True)
    n8n.events = [ereignis("begin"), ereignis("item", "Rot"), ereignis("item", ","), ereignis("item", " Blau"),
                  ereignis("end")]
    response = fragen(chefin, model_id(agent_anlegen()))
    assert response.status_code == 200
    assert stuecke(response) == ["Rot", ",", " Blau"]
    answer = apps.get_model("ki", "Message").objects.get(role="assistant")
    assert answer.content == "Rot, Blau"


def test_streaming_nur_der_erste_knoten(n8n):
    n8n.events = [ereignis("begin"), ereignis("item", "Antwort", node="a"),
                  ereignis("item", "Zwischenstand", node="b", name="Anderer Agent"), ereignis("end", node="b"),
                  ereignis("item", " fertig", node="a"), ereignis("end", node="a"),
                  ereignis("item", "danach", node="a")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert "".join(stuecke(response)) == "Antwort fertig"


def test_streaming_unbekanntes_ereignis_wird_uebersprungen(n8n):
    n8n.events = [ereignis("begin"), {"type": "status", "content": "denkt nach"}, ereignis("item", "Hallo"),
                  ereignis("end")]
    assert "".join(stuecke(fragen(konto("chefin", staff=True), model_id(agent_anlegen())))) == "Hallo"


def test_streaming_fehler_vor_dem_ersten_stueck(n8n):
    """Wie mitgeschnitten: Status 200, dann `error` - der Text von n8n geht nie in den Chat."""
    n8n.events = [ereignis("begin"), ereignis("error", "model 'gibt-es-nicht' not found")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424
    assert response.json()["detail"] == "Der Agent hat abgebrochen."
    assert "gibt-es-nicht" not in response.content.decode()
    assert not apps.get_model("ki", "Message").objects.exists()


def test_streaming_fehler_mitten_drin(n8n):
    n8n.events = [ereignis("begin"), ereignis("item", "Halb"), ereignis("error", "rate limit /intern")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 200
    raw = b"".join(response.streaming_content).decode()
    assert '"delta": "Halb"' in raw or '"delta":"Halb"' in raw
    assert "Der Agent hat abgebrochen." in raw and "/intern" not in raw
    assert apps.get_model("ki", "Message").objects.get(role="assistant").content == "Halb"


def test_streaming_ohne_ende(n8n):
    n8n.events = [ereignis("begin"), ereignis("item", "Abgeschnitten")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert fehler_im_strom(response) == ["Die Verbindung zum Agenten ist abgerissen."]
    assert apps.get_model("ki", "Message").objects.get(role="assistant").content == "Abgeschnitten"


def test_streaming_ohne_ein_stueck(n8n):
    n8n.events = [ereignis("begin"), ereignis("end")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert response.status_code == 424 and "lesbare" in response.json()["detail"]
    assert not apps.get_model("ki", "Message").objects.exists()


def test_streaming_kaputte_zeile(n8n):
    n8n.events = [ereignis("begin"), ereignis("item", "Gut")]
    n8n.events.append("kein json")  # wird unten zur Zeile `"kein json"` - ein String, kein Ereignis
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert fehler_im_strom(response) == ["Der Agent hat keine lesbare Antwort geschickt."]


def test_streaming_zu_lang(n8n, monkeypatch):
    monkeypatch.setattr(agent, "MAX_BYTES", 2_000)
    n8n.events = [ereignis("begin")] + [ereignis("item", "x" * 100) for _ in range(40)] + [ereignis("end")]
    response = fragen(konto("chefin", staff=True), model_id(agent_anlegen()))
    assert fehler_im_strom(response) == ["Die Antwort des Agenten ist zu lang."]
