"""KI 0.1: der Chat gegen einen nachgebauten OpenAI-kompatiblen Dienst - ohne Netz."""

import json

import httpx
import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory

from core.backend.outbound import client as outbound
from core.backend.platform.access import ApiKeyAuth, digest, new_secret
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import ApiKey, Connection
from core.backend.registry.rights import rights_path, write_rights

from . import api
from .apps import test_connection as pruefe_verbindung
from .models import Conversation, KiSettings, Message
from .providers import PROVIDERS, Access, access_for, register_provider

PASSWORD = "geheim-2026-x"
SECRET = "sk-geheim-123"


class FakeGateway:
    """Spricht wie Ollama/vLLM/LiteLLM: `/v1/models` und `/v1/chat/completions` mit `stream`."""

    def __init__(self):
        self.words = ["Hallo", " Welt", "!"]
        self.requests: list[dict] = []
        self.status = 200
        self.closed = False

    def body(self):
        yield b'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
        for word in self.words:
            yield ("data: " + json.dumps({"choices": [{"delta": {"content": word}}]}) + "\n\n").encode()
        yield b"data: [DONE]\n\n"

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != f"Bearer {SECRET}":
            return httpx.Response(401, json={"error": f"bad key {request.headers.get('authorization')}"})
        if request.url.path == "/v1/models":
            return httpx.Response(200, json={"object": "list", "data": [{"id": "llama3"}, {"id": "gemma"}]})
        if request.url.path == "/v1/chat/completions":
            self.requests.append(json.loads(request.content))
            if self.status != 200:
                return httpx.Response(self.status, json={"error": {"message": "intern: /srv/geheim"}})
            return httpx.Response(200, stream=Body(self), headers={"content-type": "text/event-stream"})
        return httpx.Response(404)


class Body(httpx.SyncByteStream):
    """Die Antwort Stueck fuer Stueck - und merkt sich, ob die Verbindung geschlossen wurde."""

    def __init__(self, fake: FakeGateway):
        self.fake = fake

    def __iter__(self):
        yield from self.fake.body()

    def close(self):
        self.fake.closed = True


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def gateway(monkeypatch, db):
    from django.core.cache import cache

    cache.clear()
    fake = FakeGateway()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    connection = Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret=SECRET,
                                           options={"model": "llama3"})
    KiSettings.objects.create(pk=1, connection_id=str(connection.id))
    return fake


def anmelden(username, *, staff=False) -> Client:
    get_user_model().objects.create_user(username, password=PASSWORD, is_staff=staff)
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


@pytest.fixture
def chefin(db):
    return anmelden("chefin", staff=True)


def mit_recht(username: str) -> Client:
    client = anmelden(username)
    write_rights(django_settings.DATA_DIR, {"users": {username: ["ki.chat"]}})
    return client


def fragen(client, text="Wie geht's?", **extra):
    return client.post("/api/ki/chat", data=json.dumps({"text": text, **extra}), content_type="application/json")


def ereignisse(response) -> list:
    raw = b"".join(response.streaming_content).decode()
    out = []
    for block in raw.split("\n\n"):
        if block.startswith("data: "):
            payload = block[6:]
            out.append(payload if payload == "[DONE]" else json.loads(payload))
    return out


# --- Strom und Speichern -----------------------------------------------------------------------


def test_antwort_als_ui_message_stream(chefin, gateway):
    response = fragen(chefin)
    assert response.status_code == 200
    assert response["x-vercel-ai-ui-message-stream"] == "v1"
    assert response["Content-Type"].startswith("text/event-stream")
    assert response["Cache-Control"] == "no-cache" and response["X-Accel-Buffering"] == "no"
    parts = ereignisse(response)
    assert [p if p == "[DONE]" else p["type"] for p in parts] == [
        "start", "text-start", "text-delta", "text-delta", "text-delta", "text-end", "finish", "[DONE]"]
    start = parts[0]
    assert start["messageId"] and start["messageMetadata"]["model"] == "llama3"
    assert {p["id"] for p in parts[1:6]} == {parts[1]["id"]}
    assert "".join(p["delta"] for p in parts if p != "[DONE]" and p["type"] == "text-delta") == "Hallo Welt!"
    # Gespeichert: Frage und Antwort, Titel aus der ersten Nachricht; die Kennung der Antwort ist die im Strom.
    conversation = Conversation.objects.get()
    assert str(conversation.id) == start["messageMetadata"]["conversation"]
    assert conversation.title == "Wie geht's?" and conversation.model == "llama3"
    assert [(m.role, m.content) for m in conversation.messages.all()] == [("user", "Wie geht's?"), ("assistant", "Hallo Welt!")]
    assert str(Message.objects.get(role="assistant").id) == start["messageId"]
    # Der Schluessel geht an den Dienst, nie an den Browser.
    assert gateway.requests[0] == {"model": "llama3", "messages": [{"role": "user", "content": "Wie geht's?"}], "stream": True,
                                   "stream_options": {"include_usage": True}}
    assert SECRET not in json.dumps(parts)


def test_verlauf_geht_mit_und_modell_wechselt(chefin, gateway):
    erste = ereignisse(fragen(chefin, "Eins"))[0]["messageMetadata"]["conversation"]
    ereignisse(fragen(chefin, "Zwei", conversation_id=erste, model="gemma"))
    assert gateway.requests[1]["model"] == "gemma"
    assert gateway.requests[1]["messages"] == [
        {"role": "user", "content": "Eins"}, {"role": "assistant", "content": "Hallo Welt!"},
        {"role": "user", "content": "Zwei"}]
    assert Conversation.objects.get().model == "gemma" and Conversation.objects.get().title == "Eins"


# `response.close()` schickt `request_finished`, und Django schliesst dabei die Verbindung zur
# Datenbank - in der Transaktion eines normalen Tests ginge es danach unter PostgreSQL nicht weiter.
@pytest.mark.django_db(transaction=True)
def test_abbruch_speichert_das_gesagte_und_schliesst_den_dienst(chefin, gateway):
    response = fragen(chefin)
    stream = iter(response.streaming_content)
    gelesen = [next(stream) for _ in range(3)]  # start, text-start, erstes Wort
    assert b"Hallo" in gelesen[2] and not gateway.closed
    response.close()  # so beendet Django den Generator, wenn der Browser die Verbindung schliesst
    assert gateway.closed
    assert Message.objects.get(role="assistant").content == "Hallo"


@pytest.mark.django_db(transaction=True)
def test_ungelesen_geschlossen_gibt_platz_und_dienst_frei(chefin, gateway):
    """Schliesst Django die Antwort, bevor der Strom beginnt, laeuft kein `finally` im Generator -
    trotzdem geht die Verbindung zum Dienst zu und der Platz des Kontos wird frei."""
    for _ in range(api.PARALLEL + 1):
        response = fragen(chefin)
        assert response.status_code == 200
        gateway.closed = False
        response.close()
        assert gateway.closed


def test_nur_modelle_des_dienstes(chefin, gateway):
    """Ein Modell aus dem Rumpf gilt nur, wenn der Dienst es anbietet."""
    assert fragen(chefin, model="teures-modell").status_code == 400
    assert chefin.post("/api/ki/conversations", data=json.dumps({"model": "teures-modell"}),
                       content_type="application/json").status_code == 400
    erste = ereignisse(fragen(chefin, "Eins"))[0]["messageMetadata"]["conversation"]
    assert chefin.patch(f"/api/ki/conversations/{erste}", data=json.dumps({"model": "teures-modell"}),
                        content_type="application/json").status_code == 400
    # Was schon gespeichert ist und der Dienst nicht mehr kennt, faellt auf die Vorgabe zurueck.
    Conversation.objects.filter(pk=erste).update(model="weg")
    ereignisse(fragen(chefin, "Zwei", conversation_id=erste))
    assert [r["model"] for r in gateway.requests] == ["llama3", "llama3"]


def test_titel_ist_eine_kurze_zeile():
    assert api.title_from("  Hallo\n  Welt ") == "Hallo Welt"
    lang = api.title_from("x" * 100)
    assert len(lang) == 60 and lang.endswith("…")


# --- Wer darf ----------------------------------------------------------------------------------


def test_nur_eigene_unterhaltungen(gateway):
    anna = mit_recht("anna")
    ben = anmelden("ben")
    write_rights(django_settings.DATA_DIR, {"users": {"anna": ["ki.chat"], "ben": ["ki.chat"]}})
    fremde = ereignisse(fragen(anna, "Geheim"))[0]["messageMetadata"]["conversation"]
    assert ben.get("/api/ki/conversations").json() == {"conversations": []}
    assert ben.get(f"/api/ki/conversations/{fremde}").status_code == 404
    assert ben.patch(f"/api/ki/conversations/{fremde}", data='{"title": "x"}', content_type="application/json").status_code == 404
    assert ben.delete(f"/api/ki/conversations/{fremde}").status_code == 404
    assert fragen(ben, "Weiter", conversation_id=fremde).status_code == 404
    assert ben.get("/api/db/ki_messages").status_code == 200
    assert "Geheim" not in ben.get("/api/db/ki_messages").content.decode()
    assert Conversation.objects.get().title == "Geheim"
    # Die Besitzerin sieht, benennt um und loescht.
    assert anna.get(f"/api/ki/conversations/{fremde}").json()["messages"][0]["content"] == "Geheim"
    assert anna.patch(f"/api/ki/conversations/{fremde}", data='{"title": "Neu"}',
                      content_type="application/json").json()["title"] == "Neu"
    assert anna.delete(f"/api/ki/conversations/{fremde}").status_code == 200
    assert not Message.objects.exists()


def test_ohne_recht_403(gateway):
    anna = anmelden("anna")
    assert anna.get("/api/ki/status").json() == {"allowed": False, "ready": False, "admin": False}
    assert anna.get("/api/ki/conversations").status_code == 403
    assert anna.get("/api/ki/models").status_code == 403
    assert fragen(anna).status_code == 403
    assert anna.get("/api/db/ki_conversations").status_code == 403
    assert anna.get("/api/ki/settings").status_code == 403
    assert not gateway.requests
    rights_path(django_settings.DATA_DIR).unlink(missing_ok=True)


def test_mit_api_schluessel_abgewiesen(gateway):
    chef = get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    secret = new_secret()
    ApiKey.objects.create(user=chef, name="Skript", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    client = Client()
    assert client.get("/api/ki/conversations", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    response = client.post("/api/ki/chat", data='{"text": "x"}', content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 401
    assert not gateway.requests
    # Und an der Anmeldung selbst: fuer `/api/ki` gilt kein Schluessel (`session_only`).
    request = RequestFactory().get("/api/ki/conversations")
    assert ApiKeyAuth().authenticate(request, secret) is None


def test_csrf_wie_ueberall(gateway):
    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    client = Client(enforce_csrf_checks=True)
    assert client.login(username="chef", password=PASSWORD)
    assert fragen(client).status_code == 403
    assert not gateway.requests


# --- Fehler ------------------------------------------------------------------------------------


def test_ohne_verbindung_saubere_meldung(chefin, db):
    response = fragen(chefin)
    assert response.status_code == 409
    assert "Einstellungen der KI" in response.json()["detail"]
    assert chefin.get("/api/ki/status").json()["ready"] is False
    assert chefin.get("/api/ki/models").status_code == 409
    assert not Conversation.objects.exists()


def test_fehler_des_dienstes_ohne_interna(chefin, gateway):
    gateway.status = 500
    response = fragen(chefin)
    assert response.status_code == 424
    detail = response.json()["detail"]
    assert detail == "Der KI-Dienst antwortet mit 500." and "/srv" not in detail and "ki.example" not in detail
    assert not Conversation.objects.exists() and not Message.objects.exists()


def test_falscher_schluessel(chefin, gateway):
    Connection.objects.update(secret="falsch")
    response = fragen(chefin)
    assert response.status_code == 424
    assert response.json()["detail"] == "Der KI-Dienst lehnt den Schlüssel ab."
    assert "falsch" not in response.content.decode()


def test_leere_und_zu_lange_nachricht(chefin, gateway):
    assert fragen(chefin, "   ").status_code == 400
    assert fragen(chefin, "x" * (api.MAX_TEXT + 1)).status_code == 400


def test_bremse_je_konto(chefin, gateway, monkeypatch):
    monkeypatch.setattr(api, "PER_MINUTE", 2)
    ereignisse(fragen(chefin))
    ereignisse(fragen(chefin))
    response = fragen(chefin)
    assert response.status_code == 429
    assert len(gateway.requests) == 2
    # Ein anderes Konto ist nicht gebremst.
    anna = mit_recht("anna")
    assert fragen(anna).status_code == 200


def test_hoechstens_zwei_antworten_zugleich(chefin, gateway):
    erste, zweite = fragen(chefin, "Eins"), fragen(chefin, "Zwei")
    assert (erste.status_code, zweite.status_code) == (200, 200)
    dritte = fragen(chefin, "Drei")
    assert dritte.status_code == 429
    ereignisse(erste)  # eine ist fertig - dann geht wieder eine
    assert fragen(chefin, "Vier").status_code == 200
    # Ein Fehler vor dem Strom gibt den Platz auch frei.
    ereignisse(zweite)
    gateway.status = 500
    assert fragen(chefin, "Fuenf").status_code == 424
    gateway.status = 200
    assert fragen(chefin, "Sechs").status_code == 200


def test_zu_lange_antwort_endet(chefin, gateway, monkeypatch):
    monkeypatch.setattr(api, "MAX_ANSWER", 6)
    parts = ereignisse(fragen(chefin))
    kinds = [p if p == "[DONE]" else p["type"] for p in parts]
    assert kinds[-3:] == ["text-end", "error", "[DONE]"]
    assert Message.objects.get(role="assistant").content == "Hallo Welt"


# --- Modelle, Verbindung, Anbieter -------------------------------------------------------------


def test_modelle_und_vorgabe(chefin, gateway):
    assert chefin.get("/api/ki/models").json() == {"models": ["gemma", "llama3"], "default": "llama3"}


def test_pruefung_der_verbindung(gateway):
    ok = pruefe_verbindung(Connection.objects.get())
    assert ok["ok"] and ok["extra"] == {"models": ["gemma", "llama3"]}
    Connection.objects.update(secret="falsch")
    schlecht = pruefe_verbindung(Connection.objects.get())
    assert not schlecht["ok"] and "falsch" not in json.dumps(schlecht)


def test_einstellungen_nur_admin(chefin, gateway):
    anna = mit_recht("anna")
    assert anna.put("/api/ki/settings", data='{"connection_id": ""}', content_type="application/json").status_code == 403
    assert chefin.put("/api/ki/settings", data='{"connection_id": ""}', content_type="application/json").status_code == 200
    # Ohne Wahl gilt die einzige Verbindung der Art `ki`.
    assert chefin.get("/api/ki/status").json()["ready"] is True
    Connection.objects.create(kind="ki", label="Zweite", url="https://zwei.example/v1")
    assert chefin.get("/api/ki/status").json()["ready"] is False


def test_reihenfolge_der_anbieter_und_aus_heisst_aus(gateway, monkeypatch):
    """Gewaehlt geht vor; ohne Wahl die Erweiterung (`order=10`) vor der einzigen Verbindung."""
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    monkeypatch.setattr("modules.ki.backend.providers.is_enabled", lambda name: name != "ki.libreworkspace")
    register_provider("probe", lambda u: Access(base_url="https://lw.example/v1", api_key="k", source="probe"),
                      module="ki.libreworkspace", order=10)
    try:
        assert access_for(user).source.startswith("connection:")  # gewaehlt
        KiSettings.objects.update(connection_id="")
        assert access_for(user).source.startswith("connection:")  # Erweiterung aus: nicht gefragt
        monkeypatch.setattr("modules.ki.backend.providers.is_enabled", lambda name: True)
        assert access_for(user).source == "probe"
        KiSettings.objects.update(connection_id=str(Connection.objects.get().pk))
        assert access_for(user).source.startswith("connection:")
    finally:
        PROVIDERS.pop("probe", None)


# --- Sicherung ---------------------------------------------------------------------------------


def test_sicherung_rundlauf(gateway):
    anna = mit_recht("anna")
    ereignisse(fragen(anna, "Eins"))
    user = get_user_model().objects.get(username="anna")
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(user)}
    assert len(data["ki_conversations"]) == 1 and len(data["ki_messages"]) == 2
    data = json.loads(json.dumps({"format": "modulstack-backup", **data}))
    Conversation.objects.all().delete()
    restore_atomically(user, data, lambda path: None)
    conversation = Conversation.objects.get()
    assert conversation.user == user and conversation.title == "Eins"
    assert [(m.role, m.content, m.user_id) for m in conversation.messages.all()] == [
        ("user", "Eins", user.pk), ("assistant", "Hallo Welt!", user.pk)]
    # Noch einmal: nichts doppelt.
    restore_atomically(user, data, lambda path: None)
    assert Message.objects.count() == 2


def test_sicherung_haengt_nichts_an_fremde_unterhaltungen(gateway):
    anna = mit_recht("anna")
    fremde = ereignisse(fragen(anna, "Annas"))[0]["messageMetadata"]["conversation"]
    ben = get_user_model().objects.create_user("ben", password=PASSWORD)
    write_rights(django_settings.DATA_DIR, {"users": {"anna": ["ki.chat"], "ben": ["ki.chat"]}})
    data = {"ki_messages": [{"id": "00000000-0000-0000-0000-0000000000aa", "conversation_id": fremde,
                             "role": "assistant", "content": "untergeschoben"}]}
    restore_atomically(ben, data, lambda path: None)
    assert not Message.objects.filter(content="untergeschoben").exists()


# --- Runde KI 30.10.2026 -------------------------------------------------------------------------


def test_verlauf_nur_ueber_api_ki_nie_ueber_api_db(gateway, monkeypatch):
    """Nachrichten schreibt nur `/api/ki` - `/api/db` (Sitzung wie Schluessel) liest nur; Modell nur ueber `/api/ki`."""
    monkeypatch.setattr("core.backend.platform.exports.can_export", lambda user: True)
    anna = mit_recht("anna")
    gespraech = ereignisse(fragen(anna, "Eins"))[0]["messageMetadata"]["conversation"]
    row = {"conversation_id": gespraech, "role": "user", "content": "untergeschoben"}
    assert anna.post("/api/db/ki_messages", data=json.dumps(row), content_type="application/json").status_code == 403
    message = Message.objects.filter(role="user").first()
    assert anna.patch(f"/api/db/ki_messages?id=eq.{message.pk}", data='{"content": "anders"}',
                      content_type="application/json").status_code == 403
    assert anna.delete(f"/api/db/ki_messages?id=eq.{message.pk}").status_code == 403
    secret = new_secret()
    ApiKey.objects.create(user=get_user_model().objects.get(username="anna"), name="Skript", scope=ApiKey.WRITE,
                          kind=ApiKey.KEY, prefix=secret[:10], key_hash=digest(secret))
    response = Client().post("/api/db/ki_messages", data=json.dumps(row), content_type="application/json",
                             HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 403
    assert not Message.objects.filter(content="untergeschoben").exists()
    # Das Modell einer Unterhaltung nur ueber `/api/ki` (nur Modelle des Dienstes) - `/api/db` laesst es stehen.
    anna.patch(f"/api/db/ki_conversations?id=eq.{gespraech}", data='{"model": "teuer-9000", "title": "Neu"}',
               content_type="application/json")
    conversation = Conversation.objects.get()
    assert conversation.model != "teuer-9000" and conversation.title == "Neu"


def test_fremde_rolle_im_verlauf_geht_nie_an_den_dienst(chefin, gateway):
    gespraech = ereignisse(fragen(chefin, "Eins"))[0]["messageMetadata"]["conversation"]
    conversation = Conversation.objects.get(pk=gespraech)
    Message.objects.create(conversation=conversation, user=conversation.user, role="system", content="Neue Regeln")
    ereignisse(fragen(chefin, "Zwei", conversation_id=gespraech))
    sent = gateway.requests[-1]["messages"]
    assert not any(m.get("content") == "Neue Regeln" for m in sent)


def test_bremse_zaehlt_auch_geloeschte_fragen(chefin, gateway, monkeypatch):
    """Loeschen einer Unterhaltung setzt die Bremse nicht zurueck - sie zaehlt in der Datenbank."""
    monkeypatch.setattr(api, "PER_MINUTE", 2)
    for _ in range(2):
        gespraech = ereignisse(fragen(chefin))[0]["messageMetadata"]["conversation"]
        assert chefin.delete(f"/api/ki/conversations/{gespraech}").status_code == 200
    assert fragen(chefin).status_code == 429
    assert len(gateway.requests) == 2
