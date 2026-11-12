"""KI 1.1: Antwortwege neben den Modellen (`engines.py`) - mit einem nachgebauten Antwortweg, ohne Netz."""

import json

import pytest

from . import engines
from .gateway import GatewayError, Pieces
from .models import Conversation, Message, ToolCall
from .test_ki import (FakeGateway, anmelden, chefin, daten, ereignisse, fragen, gateway,  # noqa: F401
                      mit_recht)

AGENT = "probe:eins"
ANDERER = "probe:zwei"


class Probe:
    """Ein Antwortweg wie `ki.n8n` - merkt sich jede Anfrage."""

    def __init__(self):
        self.asks: list[engines.Ask] = []
        self.words = ["Agent", " sagt", " hallo"]
        self.fail: GatewayError | None = None
        self.allowed = {"chefin": [AGENT, ANDERER], "anna": [AGENT]}
        self.on = True
        self.closed = False
        self.tokens = None

    def choices(self, user):
        return [engines.Choice(id=c, label=c.upper(), description="nur ein Test")
                for c in self.allowed.get(user.username, [])]

    def stream(self, ask):
        self.asks.append(ask)
        if self.fail is not None:
            raise self.fail
        probe = self

        class Closer:
            def close(self):
                probe.closed = True

        return Pieces((w for w in self.words), Closer(), meta={"tokens": self.tokens} if self.tokens else {})


@pytest.fixture
def probe(monkeypatch):
    found = Probe()
    monkeypatch.setattr(engines, "is_enabled", lambda module: found.on if module == "ki.probe" else True)
    engines.register_engine("probe", module="ki.probe", choices=found.choices, stream=found.stream)
    yield found
    engines.ENGINES.pop("probe", None)


def text_of(response) -> str:
    return "".join(e["delta"] for e in ereignisse(response) if isinstance(e, dict) and e.get("type") == "text-delta")


# --- Register ---------------------------------------------------------------------------------


def test_nur_angemeldete_praefixe_sind_antwortwege(probe):
    assert engines.find(AGENT) is not None
    assert engines.find("llama3:8b") is None  # Ollama-Modell mit Doppelpunkt bleibt ein Modell
    assert engines.find("probe") is None


def test_nur_erweiterungen_der_ki_melden_an():
    from core.backend.registry import RegistryError

    with pytest.raises(RegistryError):
        engines.register_engine("x", module="tickets", choices=list, stream=list)
    with pytest.raises(RegistryError):
        engines.register_engine("a:b", module="ki.x", choices=list, stream=list)


# --- Chat -------------------------------------------------------------------------------------


def test_agent_antwortet_und_wird_gespeichert(chefin, gateway, probe):
    response = fragen(chefin, "Welche Rechnungen sind offen?", model=AGENT)
    assert response.status_code == 200
    assert text_of(response) == "Agent sagt hallo"
    assert probe.closed
    conversation = Conversation.objects.get()
    assert conversation.model == AGENT
    assert [m.role for m in conversation.messages.all()] == ["user", "assistant"]
    assert gateway.requests == []  # der KI-Dienst wurde nicht gefragt
    ask = probe.asks[0]
    assert ask.question == "Welche Rechnungen sind offen?" and ask.history == []
    assert ask.conversation_id == str(conversation.id) and ask.request_id


def test_gespeicherter_agent_gilt_ohne_modell_im_rumpf(chefin, gateway, probe):
    ereignisse(fragen(chefin, "Erste Frage", model=AGENT))
    conversation = Conversation.objects.get()
    response = fragen(chefin, "Zweite Frage", conversation_id=str(conversation.id))
    assert text_of(response) == "Agent sagt hallo"
    assert probe.asks[1].history == [{"role": "user", "content": "Erste Frage"},
                                     {"role": "assistant", "content": "Agent sagt hallo"}]
    assert probe.asks[1].question == "Zweite Frage"
    assert gateway.requests == []


def test_nur_fragen_und_antworten_gehen_an_den_agenten(chefin, gateway, probe):
    """Wechselt eine Unterhaltung vom Modell zum Agenten: kein System-Prompt, keine Werkzeugdaten."""
    ereignisse(fragen(chefin, "An das Modell"))
    conversation = Conversation.objects.get()
    answer = conversation.messages.get(role=Message.ASSISTANT)
    ToolCall.objects.create(message=answer, conversation=conversation, user=answer.user, name="crm_lesen",
                            call_id="c1", connection_id="x", arguments="{}", result="GEHEIME DATEN", status=ToolCall.OK)
    ereignisse(fragen(chefin, "An den Agenten", conversation_id=str(conversation.id), model=AGENT))
    sent = json.dumps(probe.asks[0].history)
    assert "GEHEIME DATEN" not in sent and "crm_lesen" not in sent
    assert {m["role"] for m in probe.asks[0].history} <= {"user", "assistant"}
    assert "An den Agenten" not in sent  # die Frage steht nur in `question`


def test_ohne_recht_auf_den_agenten_403_ohne_aufruf(gateway, probe):
    anna = mit_recht("anna")
    assert fragen(anna, model=ANDERER).status_code == 403
    assert probe.asks == [] and not Conversation.objects.exists()
    assert anna.post("/api/ki/conversations", data=json.dumps({"model": ANDERER}),
                     content_type="application/json").status_code == 403


def test_ohne_recht_ki_chat_keine_agenten(gateway, probe):
    ohne = anmelden("anna")
    assert ohne.get("/api/ki/models").status_code == 403
    assert fragen(ohne, model=AGENT).status_code == 403
    assert probe.asks == []


def test_aus_heisst_aus(chefin, gateway, probe):
    ereignisse(fragen(chefin, "Erste Frage", model=AGENT))
    conversation = Conversation.objects.get()
    probe.on = False
    assert "agents" not in chefin.get("/api/ki/models").json()
    response = fragen(chefin, "Noch eine", conversation_id=str(conversation.id))
    assert response.status_code == 409  # nie still auf das Modell zurueck
    assert len(probe.asks) == 1 and gateway.requests == []


def test_fehler_des_agenten_laesst_nichts_stehen(chefin, gateway, probe):
    probe.fail = GatewayError("Der Agent ist nicht erreichbar.")
    response = fragen(chefin, model=AGENT)
    assert response.status_code == 424
    assert "nicht erreichbar" in response.json()["detail"]
    assert not Conversation.objects.exists() and not Message.objects.exists()


def test_token_des_agenten_zaehlen(chefin, gateway, probe):
    from .models import KiUsage

    probe.tokens = 42
    ereignisse(fragen(chefin, model=AGENT))
    assert KiUsage.objects.get().tokens == 42


def test_bestaetigung_laeuft_nicht_in_einer_agent_unterhaltung(chefin, gateway, probe):
    ereignisse(fragen(chefin, "Erste Frage", model=AGENT))
    conversation = Conversation.objects.get()
    response = chefin.post("/api/ki/chat/confirm", data=json.dumps(
        {"conversation_id": str(conversation.id), "call": "00000000-0000-0000-0000-000000000000", "action": "run"}),
        content_type="application/json")
    assert response.status_code == 409


# --- Modelle und Status -----------------------------------------------------------------------


def test_modelle_mit_agenten(chefin, gateway, probe):
    found = chefin.get("/api/ki/models").json()
    assert found["models"] == ["gemma", "llama3"]
    assert found["agents"] == [{"id": AGENT, "label": "PROBE:EINS", "description": "nur ein Test"},
                               {"id": ANDERER, "label": "PROBE:ZWEI", "description": "nur ein Test"}]
    assert json.dumps(found).count("probe:") == 2  # sonst nichts vom Antwortweg


def test_nur_agenten_ohne_verbindung_ki(chefin, probe):
    assert chefin.get("/api/ki/status").json()["ready"] is True
    assert chefin.get("/api/ki/models").json() == {"models": [], "default": "", "agents": [
        {"id": AGENT, "label": "PROBE:EINS", "description": "nur ein Test"},
        {"id": ANDERER, "label": "PROBE:ZWEI", "description": "nur ein Test"}]}
    assert text_of(fragen(chefin, model=AGENT)) == "Agent sagt hallo"
    assert fragen(chefin, model="llama3").status_code == 409  # ein Modell braucht die Verbindung


def test_dienst_weg_agenten_bleiben(chefin, gateway, probe):
    gateway.status = 500
    from django.core.cache import cache

    cache.clear()
    from core.backend.platform.models import Connection

    Connection.objects.update(secret="falsch")  # `/models` scheitert jetzt
    found = chefin.get("/api/ki/models")
    assert found.status_code == 200
    assert found.json()["models"] == [] and len(found.json()["agents"]) == 2


def test_agent_waehlen_per_patch(chefin, gateway, probe):
    created = chefin.post("/api/ki/conversations", data=json.dumps({}), content_type="application/json").json()
    changed = chefin.patch(f"/api/ki/conversations/{created['id']}", data=json.dumps({"model": AGENT}),
                           content_type="application/json")
    assert changed.status_code == 200 and changed.json()["model"] == AGENT
    assert chefin.patch(f"/api/ki/conversations/{created['id']}", data=json.dumps({"model": "probe:fremd"}),
                        content_type="application/json").status_code == 403
