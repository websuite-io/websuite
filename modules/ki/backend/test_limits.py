"""KI 1.0: Grenzen und Verbrauch - Verlauf je Antwort, Laufzeit mit Werkzeugen, Anfragen und Token je Konto und Tag."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from . import api, limits, tools
from .models import Conversation, KiAccountLimit, KiSettings, KiUsage, Message, ToolCall
from .test_ki import FakeGateway, chefin, daten, ereignisse, fragen, gateway, mit_recht  # noqa: F401
from .test_tools import anmelden as anmelden_mit_werkzeugen
from .test_tools import ereignisse as ereignisse_mit_werkzeugen
from .test_tools import frage, welt  # noqa: F401


@pytest.fixture(autouse=True)
def leerer_zwischenspeicher():
    cache.clear()


def grenzen(**values) -> None:
    KiSettings.objects.filter(pk=1).update(**values)


class Uhr:
    """Eine Uhr fuer `limits.now`, die der Test vorstellt."""

    def __init__(self):
        self.jetzt = 1000.0

    def __call__(self):
        return self.jetzt


# --- Verlauf je Antwort --------------------------------------------------------------------------


def test_aelterer_verlauf_faellt_weg_statt_zu_scheitern(chefin, gateway):
    grenzen(history_chars=limits.HISTORY_CHARS[1])  # 4 000 Zeichen
    erste = ereignisse(fragen(chefin, "a" * 1500))[0]["messageMetadata"]["conversation"]
    ereignisse(fragen(chefin, "b" * 1500, conversation_id=erste))
    ereignisse(fragen(chefin, "c" * 1500, conversation_id=erste))
    response = fragen(chefin, "d" * 1500, conversation_id=erste)
    assert response.status_code == 200
    ereignisse(response)
    messages = gateway.requests[-1]["messages"]
    assert messages[-1] == {"role": "user", "content": "d" * 1500}
    assert sum(len(m["content"]) for m in messages) <= 4000
    assert all("a" * 1500 != m["content"] for m in messages)  # das Aelteste ist weg
    assert {"role": "user", "content": "c" * 1500} in messages  # das Neueste bleibt
    # Gespeichert bleibt alles - gekuerzt wird nur, was an den Dienst geht.
    assert Message.objects.filter(conversation_id=erste).count() == 8


def test_die_letzte_frage_bleibt_auch_wenn_sie_allein_zu_lang_ist(chefin, gateway):
    grenzen(history_chars=limits.HISTORY_CHARS[1])
    erste = ereignisse(fragen(chefin, "a" * 3000))[0]["messageMetadata"]["conversation"]
    ereignisse(fragen(chefin, "b" * 9000, conversation_id=erste))
    assert gateway.requests[-1]["messages"] == [{"role": "user", "content": "b" * 9000}]


def test_eine_antwort_mit_werkzeugen_faellt_ganz_weg(db):
    """Faellt eine Runde mit Werkzeugen weg, dann mit ihren Ergebnissen - nie steht `tool` ohne Aufruf da."""
    user = get_user_model().objects.create_user("x")
    conversation = Conversation.objects.create(user=user)
    frage_alt = Message.objects.create(conversation=conversation, user=user, role=Message.USER, content="alt")
    runde = Message.objects.create(conversation=conversation, user=user, role=Message.ASSISTANT, content="")
    ToolCall.objects.create(message=runde, conversation=conversation, user=user, call_id="c1", name="affine__suchen",
                            arguments="{}", status=ToolCall.OK, result="x" * 5000)
    antwort = Message.objects.create(conversation=conversation, user=user, role=Message.ASSISTANT, content="ok")
    frage_neu = Message.objects.create(conversation=conversation, user=user, role=Message.USER, content="neu")
    rows = [frage_alt, runde, antwort, frage_neu]
    kept = api.fit(rows, 100)
    assert kept == [antwort, frage_neu]
    history = tools.history(kept)
    assert all(m["role"] != "tool" for m in history)
    # Passt alles, bleibt alles.
    assert api.fit(rows, 100_000) == rows


def test_die_frage_bleibt_wenn_runden_danach_zu_lang_werden(db):
    user = get_user_model().objects.create_user("x")
    conversation = Conversation.objects.create(user=user)
    frage_ = Message.objects.create(conversation=conversation, user=user, role=Message.USER, content="Frage")
    runden = []
    for index in range(3):
        runde = Message.objects.create(conversation=conversation, user=user, role=Message.ASSISTANT, content="")
        ToolCall.objects.create(message=runde, conversation=conversation, user=user, call_id=f"c{index}",
                                name="affine__suchen", arguments="{}", status=ToolCall.OK, result="x" * 3000)
        runden.append(runde)
    assert api.fit([frage_, *runden], 4000) == [frage_, runden[-1]]


# --- Laufzeit je Antwort ---------------------------------------------------------------------------


def test_laufzeit_gilt_fuer_alle_runden_mit_werkzeugen(welt, monkeypatch):
    uhr = Uhr()
    monkeypatch.setattr(limits, "now", uhr)
    run = tools.run

    def langsam(*args, **kwargs):
        run(*args, **kwargs)
        uhr.jetzt += limits.ANSWER_SECONDS[0] + 1  # das Werkzeug brauchte laenger als die ganze Antwort darf

    monkeypatch.setattr(tools, "run", langsam)
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]} for _ in range(5)]
    anna = anmelden_mit_werkzeugen("anna")
    parts = ereignisse_mit_werkzeugen(frage(anna, welt))
    assert parts[-1]["type"] == "error" and "zu lange" in parts[-1]["errorText"]
    assert len(welt["gateway"].requests) == 1  # keine weitere Runde nach der Zeit
    assert len(welt["mcp"].calls) == 1


def test_laufzeit_auch_wenn_der_dienst_nur_leere_zeilen_schickt(chefin, gateway, monkeypatch):
    """Die Zeit zaehlt je Zeile des Dienstes, nicht nur je Textstueck."""
    uhr = Uhr()

    def tickt():
        uhr.jetzt += 10
        return uhr.jetzt

    monkeypatch.setattr(limits, "now", tickt)

    def body():
        for _ in range(1000):
            yield b'data: {"choices":[{"delta":{}}]}\n\n'
        yield b"data: [DONE]\n\n"

    gateway.body = body
    parts = ereignisse(fragen(chefin))
    assert parts[-2]["type"] == "error" and "zu lange" in parts[-2]["errorText"]


# --- Anfragen und Token je Konto und Tag ------------------------------------------------------------


def test_tagesgrenze_je_konto_in_der_datenbank(chefin, gateway):
    grenzen(daily_requests=2)
    ereignisse(fragen(chefin, "Eins"))
    ereignisse(fragen(chefin, "Zwei"))
    response = fragen(chefin, "Drei")
    assert response.status_code == 429
    assert "heute" in response.json()["detail"]
    assert len(gateway.requests) == 2
    # Loeschen der Unterhaltungen setzt nichts zurueck.
    Conversation.objects.all().delete()
    assert fragen(chefin, "Vier").status_code == 429
    assert KiUsage.objects.get(user__username="chefin").requests == 2
    # Ein anderes Konto hat seine eigene Grenze.
    anna = mit_recht("anna")
    assert fragen(anna).status_code == 200


def test_eigene_grenze_je_konto(chefin, gateway):
    grenzen(daily_requests=1)
    ereignisse(fragen(chefin))
    assert fragen(chefin).status_code == 429
    chefin_id = get_user_model().objects.get(username="chefin").pk
    assert chefin.put(f"/api/ki/usage/{chefin_id}", data='{"daily_requests": 3, "daily_tokens": null}',
                      content_type="application/json").status_code == 200
    ereignisse(fragen(chefin))
    # 0: keine Grenze.
    chefin.put(f"/api/ki/usage/{chefin_id}", data='{"daily_requests": 0}', content_type="application/json")
    for _ in range(3):
        ereignisse(fragen(chefin))
    # Beides leer: wieder die Vorgabe.
    chefin.put(f"/api/ki/usage/{chefin_id}", data='{"daily_requests": null, "daily_tokens": null}',
               content_type="application/json")
    assert not KiAccountLimit.objects.exists()
    assert fragen(chefin).status_code == 429


def test_runden_mit_werkzeugen_zaehlen_in_die_tagesgrenze(welt):
    grenzen(daily_requests=2)
    welt["gateway"].script = [{"tools": [{"id": "s", "name": "affine__suchen", "arguments": {}}]} for _ in range(5)]
    anna = anmelden_mit_werkzeugen("anna")
    parts = ereignisse_mit_werkzeugen(frage(anna, welt))
    assert parts[-1]["type"] == "error" and "heute" in parts[-1]["errorText"]
    assert len(welt["gateway"].requests) == 2
    assert KiUsage.objects.get(user__username="anna").requests == 2


def mit_token(gateway: FakeGateway, usage: dict) -> None:
    words = gateway.words

    def body():
        for word in words:
            yield ("data: " + json.dumps({"choices": [{"delta": {"content": word}}]}) + "\n\n").encode()
        yield ("data: " + json.dumps({"choices": [], "usage": usage}) + "\n\n").encode()
        yield b"data: [DONE]\n\n"

    gateway.body = body


def test_token_zaehlen_wenn_der_dienst_sie_meldet(chefin, gateway):
    mit_token(gateway, {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8})
    ereignisse(fragen(chefin))
    assert KiUsage.objects.get(user__username="chefin").tokens == 8
    # Grenze in Token: erreicht, dann keine weitere Frage.
    grenzen(daily_tokens=8)
    assert fragen(chefin).status_code == 429
    grenzen(daily_tokens=9)
    assert fragen(chefin).status_code == 200


def test_unsinnige_token_sprengen_nichts(chefin, gateway):
    from .gateway import MAX_TOKENS

    mit_token(gateway, {"total_tokens": 10**30})
    ereignisse(fragen(chefin))
    mit_token(gateway, {"total_tokens": -5, "prompt_tokens": "viel"})
    ereignisse(fragen(chefin))
    assert KiUsage.objects.get(user__username="chefin").tokens == MAX_TOKENS


# --- Einstellungen und Uebersicht -----------------------------------------------------------------


def test_grenzen_einstellen_nur_admin_und_nur_in_der_spanne(chefin, gateway):
    anna = mit_recht("anna")
    body = json.dumps({"limits": {"history_chars": 20_000, "answer_seconds": 120, "daily_requests": 50,
                                  "daily_tokens": 100_000}})
    assert anna.put("/api/ki/settings", data=body, content_type="application/json").status_code == 403
    response = chefin.put("/api/ki/settings", data=body, content_type="application/json")
    assert response.status_code == 200
    assert response.json()["limits"] == {"history_chars": 20_000, "answer_seconds": 120, "daily_requests": 50,
                                         "daily_tokens": 100_000}
    for falsch in ({"history_chars": 10}, {"answer_seconds": 99_999}, {"daily_requests": -1},
                   {"daily_requests": 1.5}, {"daily_tokens": "viel"}, {"answer_seconds": True}, {"history_chars": None}):
        response = chefin.put("/api/ki/settings", data=json.dumps({"limits": falsch}), content_type="application/json")
        assert response.status_code == 400, falsch
    assert chefin.get("/api/ki/settings").json()["limits"]["answer_seconds"] == 120


def test_uebersicht_des_verbrauchs_nur_fuer_admins(chefin, gateway):
    anna = mit_recht("anna")
    mit_token(gateway, {"total_tokens": 7})
    ereignisse(fragen(anna))
    assert anna.get("/api/ki/usage").status_code == 403
    anna_id = get_user_model().objects.get(username="anna").pk
    assert anna.put(f"/api/ki/usage/{anna_id}", data='{"daily_requests": 0}',
                    content_type="application/json").status_code == 403
    overview = chefin.get("/api/ki/usage").json()
    rows = {row["username"]: row for row in overview["accounts"]}
    assert rows["anna"]["requests"] == 1 and rows["anna"]["tokens"] == 7
    assert rows["anna"]["requests_week"] == 1 and rows["anna"]["daily_requests"] is None
    assert rows["chefin"]["requests"] == 0  # Administratoren haben das Recht - sie stehen in der Liste
    assert overview["limits"]["daily_requests"] == limits.DAILY_REQUESTS[0]
    for falsch in ('{"daily_requests": -3}', '{"daily_tokens": 1.5}', '{"daily_requests": "x"}'):
        assert chefin.put(f"/api/ki/usage/{anna_id}", data=falsch, content_type="application/json").status_code == 400
    assert chefin.put("/api/ki/usage/999999", data='{"daily_requests": 1}',
                      content_type="application/json").status_code == 404


def test_verbrauch_nicht_mit_api_schluessel(gateway):
    """Wie alles unter `/api/ki`: nur aus der Sitzung."""
    response = Client().get("/api/ki/usage", HTTP_AUTHORIZATION="Bearer msk_irgendwas")
    assert response.status_code in (401, 403)
