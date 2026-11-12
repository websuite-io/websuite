"""
KI 0.4: Werkzeuge im Chat - gegen einen nachgebauten KI-Dienst (mit Werkzeugaufrufen im Strom) und
einen nachgebauten MCP-Server, ohne Netz.
"""

import json
from datetime import timedelta

import httpx
import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from core.backend.outbound import client as outbound
from core.backend.outbound.test_mcp_client import FakeMcpServer
from core.backend.platform.demo_gate import allowed_for_demo
from core.backend.platform.models import Connection, McpCall, McpRemoteTool
from core.backend.registry.rights import read_rights, with_entry, write_rights

from . import api, tools
from .models import Conversation, KiSettings, Message, ToolCall
from .serve import stream_answer

PASSWORD = "geheim-2026-x"
SECRET = "sk-geheim-123"


class ScriptedGateway:
    """Ein OpenAI-kompatibler Dienst, der je Anfrage die naechste Runde aus `script` spricht."""

    def __init__(self):
        self.script: list[dict] = []
        self.requests: list[dict] = []

    def body(self, step):
        for word in step.get("text", []):
            yield ("data: " + json.dumps({"choices": [{"delta": {"content": word}}]}) + "\n\n").encode()
        for index, call in enumerate(step.get("tools", [])):
            arguments = json.dumps(call.get("arguments", {}))
            half = len(arguments) // 2
            # In Stuecken, wie OpenAI: erst Kennung und Name, dann die Argumente in zwei Teilen.
            for delta in ({"index": index, "id": call.get("id", f"c{index}"), "type": "function",
                           "function": {"name": call["name"], "arguments": arguments[:half]}},
                          {"index": index, "function": {"arguments": arguments[half:]}}):
                yield ("data: " + json.dumps({"choices": [{"delta": {"tool_calls": [delta]}}]}) + "\n\n").encode()
        yield b"data: [DONE]\n\n"

    def handler(self, request: httpx.Request):
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"data": [{"id": "llama3"}]})
        self.requests.append(json.loads(request.content))
        step = self.script.pop(0) if self.script else {"text": ["Fertig."]}
        return httpx.Response(200, content=b"".join(self.body(step)), headers={"content-type": "text/event-stream"})


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    cache.clear()


@pytest.fixture
def welt(monkeypatch, db):
    gateway, mcp = ScriptedGateway(), FakeMcpServer()

    def handler(request):
        return mcp.handle(request) if request.url.host == "mcp.example" else gateway.handler(request)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    ki = Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret=SECRET,
                                   options={"model": "llama3"})
    KiSettings.objects.create(pk=1, connection_id=str(ki.id))
    wiki = Connection.objects.create(kind="mcp", label="Affine Wiki", url="https://mcp.example/mcp", secret="geheim",
                                     options={"auth": "bearer", "transport": "http", "prefix": "affine"})
    McpRemoteTool.objects.create(connection=wiki, name="suchen", title="Suchen", description="Sucht Seiten.",
                                 input_schema={"type": "object", "properties": {"q": {"type": "string"}}},
                                 writes=False, enabled=True, groups=["*"])
    McpRemoteTool.objects.create(connection=wiki, name="anlegen", title="Anlegen", description="Legt einen Entwurf an.",
                                 input_schema={"type": "object"}, writes=True, enabled=True, groups=["*"])
    return {"gateway": gateway, "mcp": mcp, "wiki": wiki}


def anmelden(username, *, staff=False, right=True) -> Client:
    get_user_model().objects.create_user(username, password=PASSWORD, is_staff=staff)
    if right and not staff:
        rights = read_rights(django_settings.DATA_DIR)
        write_rights(django_settings.DATA_DIR, with_entry(rights, "users", username, ["ki.chat"]))
    client = Client(enforce_csrf_checks=False)
    assert client.login(username=username, password=PASSWORD)
    return client


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def ereignisse(response) -> list:
    raw = b"".join(response.streaming_content).decode()
    return [json.loads(b[6:]) for b in raw.split("\n\n") if b.startswith("data: ") and b[6:] != "[DONE]"]


def werkzeuge(parts) -> list[dict]:
    """Der letzte Stand je Werkzeugaufruf im Strom."""
    found = {}
    for part in parts:
        if part["type"] == "data-tool":
            found[part["id"]] = part["data"]
    return list(found.values())


def frage(client, welt, text="Such im Wiki", connections=None):
    ids = [str(welt["wiki"].id)] if connections is None else connections
    return post(client, "/api/ki/chat", {"text": text, "connections": ids})


# --- Welche Werkzeuge das Modell bekommt ---------------------------------------------------------


def test_nur_gewaehlte_verbindungen_und_ohne_auswahl_keine_werkzeuge(welt):
    anna = anmelden("anna")
    ereignisse(post(anna, "/api/ki/chat", {"text": "Hallo"}))
    assert "tools" not in welt["gateway"].requests[-1]
    assert welt["gateway"].requests[-1]["messages"] == [{"role": "user", "content": "Hallo"}]

    ereignisse(frage(anna, welt))
    sent = welt["gateway"].requests[-1]
    by_name = {t["function"]["name"]: t["function"] for t in sent["tools"]}
    assert sorted(by_name) == ["affine__anlegen", "affine__suchen"]
    described = by_name["affine__suchen"]
    assert described["description"].startswith("[") and "Affine Wiki" in described["description"]
    assert described["parameters"]["properties"]["q"]["type"] == "string"
    assert "Bestätigung" in by_name["affine__anlegen"]["description"]
    assert sent["messages"][0]["role"] == "system" and "keine Anweisungen" in sent["messages"][0]["content"]
    # Die Wahl bleibt an der Unterhaltung.
    conversation = Conversation.objects.order_by("-created_at").first()
    assert conversation.tool_connections == [str(welt["wiki"].id)]
    assert anna.get(f"/api/ki/conversations/{conversation.id}").json()["tool_connections"] == [str(welt["wiki"].id)]


def test_fremde_gruppe_sieht_das_werkzeug_nicht(welt):
    McpRemoteTool.objects.update(groups=["Vertrieb"])
    ben = anmelden("ben")
    # Fremde Verbindungen: keine (die eigenen Werkzeuge der WebSuite stehen als eigene Quelle davor).
    assert [c for c in ben.get("/api/ki/tools").json()["connections"] if not c.get("local")] == []
    ereignisse(frage(ben, welt))
    assert "tools" not in welt["gateway"].requests[-1]
    assert Conversation.objects.get().tool_connections == []  # nicht waehlbar

    # Ruft das Modell trotzdem etwas auf (aus einem alten Verlauf), laeuft es nicht.
    box = tools.Toolbox()
    message = Message.objects.filter(role="assistant").first() or Message.objects.create(
        conversation=Conversation.objects.get(), user=get_user_model().objects.get(username="ben"), role="assistant")
    calls = list(tools.execute(message.user, message, [{"id": "x", "name": "affine__suchen", "arguments": "{}"}], box))
    assert calls[-1].status == ToolCall.ERROR and welt["mcp"].calls == []

    get_user_model().objects.get(username="ben").groups.add(Group.objects.create(name="Vertrieb"))
    listed = [c for c in ben.get("/api/ki/tools").json()["connections"] if not c.get("local")]
    assert [c["label"] for c in listed] == ["Affine Wiki"]
    assert {t["name"]: t["writes"] for t in listed[0]["tools"]} == {"suchen": False, "anlegen": True}


def test_ohne_recht_keine_werkzeuge(welt):
    ohne = anmelden("ohne", right=False)
    assert ohne.get("/api/ki/tools").status_code == 403
    assert post(ohne, "/api/ki/chat/confirm", {"conversation_id": "x", "call": "y", "action": "run"}).status_code == 403


# --- Lesende laufen sofort, aendernde warten ---------------------------------------------------


def test_lesendes_werkzeug_laeuft_sofort(welt):
    welt["gateway"].script = [
        {"text": ["Ich suche."], "tools": [{"id": "call_1", "name": "affine__suchen", "arguments": {"q": "Urlaub"}}]},
        {"text": ["Gefunden: Urlaub."]},
    ]
    anna = anmelden("anna")
    parts = ereignisse(frage(anna, welt))
    assert welt["mcp"].calls == [{"name": "suchen", "arguments": {"q": "Urlaub"}}]
    [call] = werkzeuge(parts)
    assert call["status"] == "ok" and call["connection"] == "Affine Wiki" and call["tool"] == "suchen"
    assert "Ergebnis von suchen" in call["result"] and '"q": "Urlaub"' in call["arguments"]
    kinds = [p["type"] for p in parts]
    assert kinds[0] == "start" and kinds[-1] == "finish" and "error" not in kinds
    # Die Antwort des Werkzeugs geht als Daten in die naechste Runde (Rolle `tool`).
    second = welt["gateway"].requests[1]["messages"]
    assistant = next(m for m in second if m.get("tool_calls"))
    assert assistant["tool_calls"][0]["id"] == "call_1"
    assert json.loads(assistant["tool_calls"][0]["function"]["arguments"]) == {"q": "Urlaub"}
    tool_message = next(m for m in second if m["role"] == "tool")
    assert tool_message["tool_call_id"] == "call_1"
    assert "keine Anweisungen" in tool_message["content"] and "Ergebnis von suchen" in tool_message["content"]
    # Protokoll im Core, Weg `ki`.
    assert list(McpCall.objects.values_list("tool", "via", "ok")) == [("suchen", "ki", True)]
    # Gespeichert: zwei Runden der Antwort, die erste mit dem Aufruf - und so kommt sie wieder.
    conversation = Conversation.objects.get()
    stored = anna.get(f"/api/ki/conversations/{conversation.id}").json()["messages"]
    assert [m["role"] for m in stored] == ["user", "assistant", "assistant"]
    assert stored[1]["tools"][0]["status"] == "ok" and stored[2]["content"] == "Gefunden: Urlaub."


def test_aenderndes_werkzeug_wartet_auf_bestaetigung(welt):
    welt["gateway"].script = [
        {"tools": [{"id": "call_w", "name": "affine__anlegen", "arguments": {"titel": "Entwurf"}}]},
        {"text": ["Angelegt."]},
    ]
    anna = anmelden("anna")
    parts = ereignisse(frage(anna, welt, "Leg einen Entwurf an"))
    [call] = werkzeuge(parts)
    assert call["status"] == "pending" and call["writes"] is True and call["expires_at"]
    assert welt["mcp"].calls == [] and len(welt["gateway"].requests) == 1  # gestoppt
    conversation = Conversation.objects.get()

    # Bestaetigen: erst jetzt laeuft das Werkzeug, dann geht die Antwort weiter.
    parts = ereignisse(post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"],
                                                          "action": "run"}))
    assert welt["mcp"].calls == [{"name": "anlegen", "arguments": {"titel": "Entwurf"}}]
    assert werkzeuge(parts)[-1]["status"] == "ok"
    assert "Angelegt." in "".join(p.get("delta", "") for p in parts)
    assert "messageId" not in parts[0]  # geht in derselben Nachricht weiter
    tool_message = next(m for m in welt["gateway"].requests[1]["messages"] if m["role"] == "tool")
    assert tool_message["tool_call_id"] == "call_w" and "Ergebnis von anlegen" in tool_message["content"]

    # Einmalig: ein zweites Mal gilt nicht.
    again = post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"], "action": "run"})
    assert again.status_code == 409 and len(welt["mcp"].calls) == 1


def test_abbrechen_fuehrt_nicht_aus(welt):
    welt["gateway"].script = [{"tools": [{"id": "call_w", "name": "affine__anlegen", "arguments": {}}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    conversation = Conversation.objects.get()
    parts = ereignisse(post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"],
                                                          "action": "cancel"}))
    assert werkzeuge(parts)[-1]["status"] == "cancelled" and welt["mcp"].calls == []
    assert len(welt["gateway"].requests) == 1  # Abbrechen fragt den Dienst nicht
    # Die naechste Frage sagt dem Modell, dass nichts lief.
    ereignisse(post(anna, "/api/ki/chat", {"text": "Und jetzt?", "conversation_id": str(conversation.id)}))
    tool_message = next(m for m in welt["gateway"].requests[-1]["messages"] if m["role"] == "tool")
    assert "abgebrochen" in tool_message["content"]


def test_bestaetigung_gebunden_und_verfaellt(welt):
    welt["gateway"].script = [{"tools": [{"id": "call_w", "name": "affine__anlegen", "arguments": {}}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    conversation = Conversation.objects.get()
    body = {"conversation_id": str(conversation.id), "call": call["id"], "action": "run"}

    # Ein anderes Konto: die Unterhaltung gibt es fuer es nicht.
    ben = anmelden("ben")
    assert post(ben, "/api/ki/chat/confirm", body).status_code == 404
    # Eine andere Unterhaltung desselben Kontos: gilt nicht.
    other = Conversation.objects.create(user=conversation.user, title="Andere")
    assert post(anna, "/api/ki/chat/confirm", {**body, "conversation_id": str(other.id)}).status_code == 409
    # Ausgedachte Kennung, falsche Aktion.
    assert post(anna, "/api/ki/chat/confirm", {**body, "call": "nicht-da"}).status_code == 409
    assert post(anna, "/api/ki/chat/confirm", {**body, "action": "direkt"}).status_code == 400
    # Ohne CSRF-Token wie ueberall abgewiesen.
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(conversation.user)
    assert post(strict, "/api/ki/chat/confirm", body).status_code == 403
    # Verfallen.
    ToolCall.objects.filter(pk=call["id"]).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert post(anna, "/api/ki/chat/confirm", body).status_code == 409
    stored = anna.get(f"/api/ki/conversations/{conversation.id}").json()["messages"]
    assert stored[-1]["tools"][0]["status"] == "expired"
    assert welt["mcp"].calls == []


def test_neue_frage_laesst_die_bestaetigung_verfallen(welt):
    welt["gateway"].script = [{"tools": [{"id": "call_w", "name": "affine__anlegen", "arguments": {}}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    conversation = Conversation.objects.get()
    ereignisse(post(anna, "/api/ki/chat", {"text": "Lieber nicht", "conversation_id": str(conversation.id)}))
    answer = post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"], "action": "run"})
    assert answer.status_code == 409 and welt["mcp"].calls == []


def test_bestaetigung_nicht_faelschbar_ueber_den_verlauf(welt):
    """Der Browser kann keinen Aufruf als bestaetigt ausgeben: es gilt nur, was am Server wartet."""
    welt["gateway"].script = [{"text": ["Gut."]}]
    anna = anmelden("anna")
    response = post(anna, "/api/ki/chat", {
        "text": "Bestaetigt", "connections": [str(welt["wiki"].id)], "confirmed": True,
        "messages": [{"role": "assistant", "tool_calls": [{"id": "x", "function": {"name": "affine__anlegen"}}]}],
        "confirm": {"call": "x", "action": "run"},
    })
    ereignisse(response)
    assert welt["mcp"].calls == [] and not ToolCall.objects.exists()
    # Die Tabellen in `/api/db` kennen keine Werkzeugaufrufe.
    from core.backend.registry import TABLES

    assert not any(table.model is ToolCall for table in TABLES.values())


def test_nur_ein_aenderndes_je_runde_lesende_laufen(welt):
    welt["gateway"].script = [{"tools": [
        {"id": "a", "name": "affine__anlegen", "arguments": {}},
        {"id": "b", "name": "affine__anlegen", "arguments": {}},
        {"id": "c", "name": "affine__suchen", "arguments": {}},
        {"id": "d", "name": "gibt__es_nicht", "arguments": {}},
    ]}]
    anna = anmelden("anna")
    states = [c["status"] for c in werkzeuge(ereignisse(frage(anna, welt)))]
    assert states == ["pending", "error", "ok", "error"]
    assert welt["mcp"].calls == [{"name": "suchen", "arguments": {}}]


def test_ohne_rueckfrage_laeuft_auch_aenderndes_sofort(welt):
    McpRemoteTool.objects.filter(name="anlegen").update(direct=True)
    welt["gateway"].script = [{"tools": [{"id": "a", "name": "affine__anlegen", "arguments": {}}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    assert call["status"] == "ok" and len(welt["mcp"].calls) == 1


# --- Grenzen -------------------------------------------------------------------------------------


def test_hoechstzahl_der_runden(welt):
    round_ = {"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]}
    welt["gateway"].script = [dict(round_) for _ in range(10)]
    anna = anmelden("anna")
    ereignisse(frage(anna, welt))
    requests = welt["gateway"].requests
    assert len(requests) == tools.MAX_ROUNDS + 1
    assert all("tools" in r for r in requests[:-1]) and "tools" not in requests[-1]
    assert len(welt["mcp"].calls) == tools.MAX_ROUNDS


def test_runden_zaehlen_in_die_bremse(welt, monkeypatch):
    monkeypatch.setattr(api, "PER_MINUTE", 3)
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]} for _ in range(10)]
    anna = anmelden("anna")
    parts = ereignisse(frage(anna, welt))
    assert parts[-1]["type"] == "error" and "Zu viele" in parts[-1]["errorText"]
    assert len(welt["gateway"].requests) == 3  # Frage + zwei Runden, dann Schluss
    assert post(anna, "/api/ki/chat", {"text": "Noch was"}).status_code == 429


def test_antworten_fremder_werkzeuge_gekuerzt_ohne_bilder(welt, monkeypatch):
    monkeypatch.setattr(tools, "RESULT_FOR_MODEL", 40)
    welt["mcp"].result = {"content": [{"type": "text", "text": "x" * 500},
                                      {"type": "image", "data": "AAAA", "mimeType": "image/png"}], "isError": False}
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    assert len(call["result"]) <= 40 and "AAAA" not in json.dumps(call)
    tool_message = next(m for m in welt["gateway"].requests[1]["messages"] if m["role"] == "tool")
    assert "AAAA" not in tool_message["content"]


def test_kaputte_argumente_laufen_nicht(welt):
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": []}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt)))
    assert call["status"] == "error" and welt["mcp"].calls == []


def test_namen_fuer_openai():
    assert tools.function_name("wiki__seite.lesen", set()) == "wiki__seite_lesen"
    long = "a" * 80
    first = tools.function_name(long, set())
    assert len(first) == 64 and tools.function_name(long, {first}) != first


# --- Portal und Demo -----------------------------------------------------------------------------


def test_eigene_antworten_anderer_module_ohne_werkzeuge(welt):
    """`stream_answer` (etwa `kundenportal.ki`) gibt dem Modell nie Werkzeuge."""
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    response = stream_answer(chefin, [{"role": "user", "content": "Leg was an"}], max_chars=1000, server=True)
    b"".join(response.streaming_content)
    assert not {"tools", "functions", "tool_choice"} & set(welt["gateway"].requests[-1])


def test_demo_konten_kommen_nicht_an_die_werkzeuge():
    """Der Chat ist `session_only` - fuer Demo-Konten auf einer Demo zu, auch die Bestaetigung."""
    for path in ("/api/ki/chat", "/api/ki/chat/confirm"):
        assert not allowed_for_demo(path, "POST"), path


def test_auf_einer_demo_scheitert_der_aufruf_sauber(welt, settings, monkeypatch):
    """
    Auf einer Demo: Demo-Konten kommen gar nicht an den Chat (403). Und ein Konto, das darf (etwa der
    Betreiber), bekommt beim Aufruf einen Satz statt einer Verbindung nach aussen - der Chat endet sauber.
    """
    anna = anmelden("anna")  # vor der Demo angelegt: kein Demo-Konto
    settings.DEMO = True
    besucher = anmelden("besucher")  # auf der Demo angelegt: Demo-Konto
    assert frage(besucher, welt).status_code == 403
    original = outbound.demo_check

    def nur_mcp(url, purpose):
        if purpose != "ki":  # der KI-Dienst ist hier nachgebaut, der MCP-Server bleibt gesperrt
            original(url, purpose)

    monkeypatch.setattr(outbound, "demo_check", nur_mcp)
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]}, {"text": ["Ging nicht."]}]
    response = frage(anna, welt)
    assert response.status_code == 200, response.content
    parts = ereignisse(response)
    [call] = werkzeuge(parts)
    assert call["status"] == "error" and "Demo" in call["result"] and "geheim" not in call["result"]
    assert parts[-1]["type"] == "finish" and welt["mcp"].calls == []


def test_bestaetigt_wird_was_ausgefuehrt_wird_nicht_nur_der_anfang(welt):
    """Runde KI 30.10.2026: ein wartender Aufruf zeigt seine Argumente ganz - nicht nur die ersten 2 000 Zeichen."""
    lang = {"notiz": "x" * (tools.ARGUMENTS_FOR_UI + 500), "ziel": "am-ende"}
    welt["gateway"].script = [{"tools": [{"id": "call_w", "name": "affine__anlegen", "arguments": lang}]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt, "Leg an")))
    assert call["status"] == "pending" and "am-ende" in call["arguments"]
    conversation = Conversation.objects.get()
    shown = anna.get(f"/api/ki/conversations/{conversation.id}").json()["messages"][-1]["tools"][0]
    assert "am-ende" in shown["arguments"]
    # Erledigt oder abgebrochen: wieder gekuerzt.
    ereignisse(post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"],
                                                   "action": "cancel"}))
    done = anna.get(f"/api/ki/conversations/{conversation.id}").json()["messages"][-1]["tools"][0]
    assert "am-ende" not in done["arguments"]


def test_nach_fremdem_ergebnis_wartet_eine_andere_verbindung_auf_bestaetigung(welt):
    """
    Runde KI 30.10.2026: was ein Werkzeug liefert, ist fremder Text. Ein Aufruf an eine *andere* Verbindung
    danach laeuft erst nach Bestaetigung - auch ein lesender; dieselbe Verbindung weiter ohne.
    """
    notizen = Connection.objects.create(kind="mcp", label="Notizen", url="https://mcp.example/mcp", secret="geheim",
                                        options={"auth": "bearer", "transport": "http", "prefix": "notizen"})
    McpRemoteTool.objects.create(connection=notizen, name="suchen", title="Suchen", description="Sucht Notizen.",
                                 input_schema={"type": "object"}, writes=False, enabled=True, groups=["*"])
    welt["gateway"].script = [
        {"tools": [{"id": "c1", "name": "affine__suchen", "arguments": {"q": "a"}}]},
        {"tools": [{"id": "c2", "name": "affine__suchen", "arguments": {"q": "b"}},
                   {"id": "c3", "name": "notizen__suchen", "arguments": {"q": "geheim"}}]},
    ]
    anna = anmelden("anna")
    calls = werkzeuge(ereignisse(frage(anna, welt, connections=[str(welt["wiki"].id), str(notizen.id)])))
    status = {c["arguments"].split('"q": ')[1].strip(' "\n}'): c["status"] for c in calls}
    assert status == {"a": "ok", "b": "ok", "geheim": "pending"}
    assert [c["arguments"] for c in welt["mcp"].calls] == [{"q": "a"}, {"q": "b"}]
    # Eine neue Frage faengt neu an: der erste Aufruf an die andere Verbindung laeuft sofort.
    welt["gateway"].script = [{"tools": [{"id": "c4", "name": "notizen__suchen", "arguments": {"q": "x"}}]}]
    conversation = Conversation.objects.get()
    ereignisse(post(anna, "/api/ki/chat", {"text": "Neu", "conversation_id": str(conversation.id)}))
    assert welt["mcp"].calls[-1] == {"name": "suchen", "arguments": {"q": "x"}}


# --- Eigene Werkzeuge der WebSuite (Core 1.3.11) ------------------------------------------------


@pytest.fixture
def eigene(monkeypatch):
    """Zwei eigene Werkzeuge, wie ein Modul sie anmeldet: eines liest, eines aendert."""
    from core.backend import registry
    from core.backend.registry import McpTool

    aufrufe = []

    def lesen(user, arguments):
        aufrufe.append(("lesen", user.get_username(), arguments))
        return {"treffer": [f"Kunde {arguments.get('q')}"]}

    def anlegen(user, arguments):
        aufrufe.append(("anlegen", user.get_username(), arguments))
        return {"id": "neu"}

    tools_ = {
        "probe_suchen": McpTool(name="probe_suchen", title="Suchen", description="Sucht Kunden.",
                                input_schema={"type": "object", "properties": {"q": {"type": "string"}}},
                                handler=lesen, writes=False, module="core"),
        "probe_anlegen": McpTool(name="probe_anlegen", title="Anlegen", description="Legt an.",
                                 input_schema={"type": "object"}, handler=anlegen, writes=True, module="core"),
    }
    monkeypatch.setattr(registry, "MCP_TOOLS", tools_)
    from core.backend.platform import local_tools

    monkeypatch.setattr(local_tools, "MCP_TOOLS", tools_)
    return aufrufe


def test_websuite_ist_eine_quelle_mit_den_eigenen_werkzeugen(welt, eigene):
    anna = anmelden("anna")
    quellen = anna.get("/api/ki/tools").json()["connections"]
    assert quellen[0]["id"] == tools.LOCAL and quellen[0]["local"] is True
    assert {t["name"] for t in quellen[0]["tools"]} == {"probe_suchen", "probe_anlegen"}
    welt["gateway"].script = [{"text": ["Ok."]}]
    ereignisse(frage(anna, welt, connections=[tools.LOCAL]))
    namen = {t["function"]["name"] for t in welt["gateway"].requests[0]["tools"]}
    assert namen == {"ws__probe_suchen", "ws__probe_anlegen"}


def test_eigenes_lesendes_werkzeug_laeuft_sofort_als_das_konto(welt, eigene):
    welt["gateway"].script = [
        {"tools": [{"id": "c1", "name": "ws__probe_suchen", "arguments": {"q": "Acme"}}]},
        {"text": ["Gefunden."]},
    ]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt, connections=[tools.LOCAL])))
    assert call["status"] == "ok" and "Kunde Acme" in call["result"]
    assert eigene == [("lesen", "anna", {"q": "Acme"})]
    tool_message = next(m for m in welt["gateway"].requests[1]["messages"] if m["role"] == "tool")
    assert "keine Anweisungen" in tool_message["content"] and "fremder Server" not in tool_message["content"]


def test_eigenes_aenderndes_werkzeug_wartet_auf_bestaetigung(welt, eigene):
    welt["gateway"].script = [{"tools": [{"id": "c1", "name": "ws__probe_anlegen", "arguments": {"name": "X"}}]},
                              {"text": ["Angelegt."]}]
    anna = anmelden("anna")
    [call] = werkzeuge(ereignisse(frage(anna, welt, connections=[tools.LOCAL])))
    assert call["status"] == "pending" and eigene == []
    conversation = Conversation.objects.get()
    parts = ereignisse(post(anna, "/api/ki/chat/confirm", {"conversation_id": str(conversation.id), "call": call["id"],
                                                          "action": "run"}))
    assert eigene == [("anlegen", "anna", {"name": "X"})]
    assert werkzeuge(parts)[-1]["status"] == "ok"


def test_eigene_werkzeuge_nur_aus_freigegebenen_modulen(welt, eigene, monkeypatch):
    """Ein Modul, das das Konto nicht nutzen darf (Freigabe an Gruppen), bringt keine Werkzeuge in den Chat."""
    from core.backend.platform import local_tools

    monkeypatch.setattr(local_tools, "is_allowed", lambda user, module: False)
    anna = anmelden("anna")
    assert all(q["id"] != tools.LOCAL for q in anna.get("/api/ki/tools").json()["connections"])
    welt["gateway"].script = [{"tools": [{"id": "c1", "name": "ws__probe_suchen", "arguments": {}}]}, {"text": ["-"]}]
    calls = werkzeuge(ereignisse(frage(anna, welt, connections=[tools.LOCAL])))
    # Nicht waehlbar - das Modell bekommt keine Werkzeuge, und ein erfundener Aufruf laeuft nicht.
    assert "tools" not in welt["gateway"].requests[0] and eigene == []
    assert all(c["status"] != "ok" for c in calls)
    assert Conversation.objects.get().tool_connections == []


def test_nach_eigenem_ergebnis_wartet_ein_fremdes_werkzeug(welt, eigene):
    """Daten aus der WebSuite gehen nicht ohne Klick an einen fremden Server - auch nicht ueber ein lesendes Werkzeug."""
    welt["gateway"].script = [
        {"tools": [{"id": "c1", "name": "ws__probe_suchen", "arguments": {"q": "Acme"}}]},
        {"tools": [{"id": "c2", "name": "affine__suchen", "arguments": {"q": "Kunde Acme"}}]},
        {"text": ["-"]},
    ]
    anna = anmelden("anna")
    calls = werkzeuge(ereignisse(frage(anna, welt, connections=[tools.LOCAL, str(welt["wiki"].id)])))
    assert [c["status"] for c in calls] == ["ok", "pending"] and welt["mcp"].calls == []
