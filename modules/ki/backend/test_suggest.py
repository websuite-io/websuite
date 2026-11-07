"""KI 0.2: Vorschläge an Textfeldern - Register, Rechte, Strom; gegen einen nachgebauten Dienst."""

import json

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey
from core.backend.registry import RegistryError
from core.backend.registry.rights import write_rights

from . import api, suggest
from .models import Conversation, Message
from .suggest import CONTEXTS, Context, Option, register_context
from .test_ki import PASSWORD, SECRET, anmelden, daten, ereignisse, gateway, mit_recht  # noqa: F401 - Fixtures

GEHEIM = "Interna, die nicht hinausgehen"


def probe(user, object_id, field, options):
    """Ein Kontext zum Pruefen: `7` gibt es, alles andere nicht; `intern` haengt mehr an."""
    if object_id != "7":
        return None
    text = "Probe 7: Drucker streikt"
    if options.get("intern"):
        text += "\n" + GEHEIM
    return Context(title="Probe 7", task="Schreibe eine Antwort.", text=text)


@pytest.fixture(autouse=True)
def kontext(monkeypatch):
    monkeypatch.setitem(CONTEXTS, "ki.probe", suggest.ContextProvider(
        kind="ki.probe", build=probe, module="ki", fields=("reply",),
        options=(Option("intern", label=lambda: "Intern mitsenden"),)))


def ziel(**extra):
    return {"kind": "ki.probe", "id": "7", "field": "reply", **extra}


def kontext_holen(client, **extra):
    return client.post("/api/ki/suggest/context", data=json.dumps(ziel(**extra)), content_type="application/json")


def vorschlagen(client, **extra):
    return client.post("/api/ki/suggest", data=json.dumps(ziel(**extra)), content_type="application/json")


@pytest.fixture
def chefin(db):
    return anmelden("chefin", staff=True)


def test_kontext_zeigt_was_gesendet_wird_ohne_den_dienst(chefin, gateway):
    response = kontext_holen(chefin)
    assert response.status_code == 200
    assert response.json() == {"title": "Probe 7", "task": "Schreibe eine Antwort.", "text": "Probe 7: Drucker streikt",
                               "options": [{"name": "intern", "label": "Intern mitsenden", "hint": "", "value": False}]}
    assert GEHEIM in kontext_holen(chefin, options={"intern": True}).json()["text"]
    assert not gateway.requests


def test_vorschlag_als_strom_und_nichts_gespeichert(chefin, gateway):
    response = vorschlagen(chefin, instruction="  freundlich,\n kurz ", draft="Hallo Anna,")
    assert response.status_code == 200
    assert response["x-vercel-ai-ui-message-stream"] == "v1" and response["X-Accel-Buffering"] == "no"
    parts = ereignisse(response)
    assert [p if p == "[DONE]" else p["type"] for p in parts] == [
        "start", "text-start", "text-delta", "text-delta", "text-delta", "text-end", "finish", "[DONE]"]
    assert "".join(p["delta"] for p in parts if p != "[DONE]" and p["type"] == "text-delta") == "Hallo Welt!"
    sent = gateway.requests[0]
    assert sent["model"] == "llama3" and sent["stream"] is True
    system, frage = sent["messages"]
    assert system["role"] == "system" and system["content"].endswith("Schreibe eine Antwort.")
    assert frage == {"role": "user", "content": "Probe 7: Drucker streikt\n\nBisheriger Entwurf:\nHallo Anna,"
                                                "\n\nAnweisung: freundlich, kurz"}
    assert GEHEIM not in json.dumps(sent)  # ohne Schalter nicht
    # Ein Vorschlag ist keine Unterhaltung.
    assert not Conversation.objects.exists() and not Message.objects.exists()
    assert SECRET not in json.dumps(parts)


def test_schalter_kommen_vom_anbieter_und_unbekannte_zaehlen_nicht(chefin, gateway):
    ereignisse(vorschlagen(chefin, options={"intern": True, "alles": True}))
    assert GEHEIM in gateway.requests[0]["messages"][1]["content"]


def test_fremder_oder_unbekannter_kontext_404(chefin, gateway):
    assert vorschlagen(chefin, id="8").status_code == 404
    assert kontext_holen(chefin, id="8").status_code == 404
    assert vorschlagen(chefin, kind="ki.gibtsnicht").status_code == 404
    assert vorschlagen(chefin, field="betreff").status_code == 404
    assert vorschlagen(chefin, id="").status_code == 404
    assert not gateway.requests


def test_ohne_recht_403_mit_recht_geht_es(gateway):
    anna = anmelden("anna")
    assert kontext_holen(anna).status_code == 403
    assert vorschlagen(anna).status_code == 403
    assert not gateway.requests
    ben = mit_recht("ben")
    assert vorschlagen(ben).status_code == 200


def test_mit_api_schluessel_abgewiesen(gateway):
    chef = get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    secret = new_secret()
    ApiKey.objects.create(user=chef, name="Skript", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    client = Client()
    for path in ("/api/ki/suggest", "/api/ki/suggest/context"):
        response = client.post(path, data=json.dumps(ziel()), content_type="application/json",
                               HTTP_AUTHORIZATION=f"Bearer {secret}")
        assert response.status_code == 401
    assert not gateway.requests


def test_csrf_wie_ueberall(gateway):
    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    client = Client(enforce_csrf_checks=True)
    assert client.login(username="chef", password=PASSWORD)
    assert vorschlagen(client).status_code == 403
    assert not gateway.requests


def test_bremse_und_laengen(chefin, gateway, monkeypatch):
    assert vorschlagen(chefin, instruction="x" * (api.MAX_INSTRUCTION + 1)).status_code == 400
    assert vorschlagen(chefin, draft="x" * (api.MAX_TEXT + 1)).status_code == 400
    monkeypatch.setattr(api, "PER_MINUTE", 2)
    ereignisse(vorschlagen(chefin))
    ereignisse(vorschlagen(chefin))
    assert vorschlagen(chefin).status_code == 429
    assert len(gateway.requests) == 2


def test_fehler_des_dienstes_ohne_interna_und_platz_frei(chefin, gateway):
    gateway.status = 500
    response = vorschlagen(chefin)
    assert response.status_code == 424
    assert "/srv" not in response.json()["detail"]
    gateway.status = 200
    # Der Fehler hat den Platz freigegeben - zwei gehen wieder zugleich.
    assert (vorschlagen(chefin).status_code, vorschlagen(chefin).status_code) == (200, 200)


def test_ohne_verbindung_409(chefin, db):
    assert vorschlagen(chefin).status_code == 409


def test_zu_langer_vorschlag_endet(chefin, gateway, monkeypatch):
    monkeypatch.setattr(api, "MAX_SUGGESTION", 6)
    kinds = [p if p == "[DONE]" else p["type"] for p in ereignisse(vorschlagen(chefin))]
    assert kinds[-3:] == ["text-end", "error", "[DONE]"]


def test_aus_heisst_aus_und_freigabe_des_moduls(chefin, gateway, monkeypatch, settings):
    from core.backend.registry.access import write_access

    monkeypatch.setitem(CONTEXTS, "ki.probe", suggest.ContextProvider(
        kind="ki.probe", build=probe, module="ki.probe", fields=("reply",)))
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"ki.probe"})))
    assert vorschlagen(chefin).status_code == 404
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset()))
    # Das Konto darf das Modul des Kontexts nicht sehen: dann gibt es ihn nicht.
    anna = mit_recht("anna")
    write_access(django_settings.DATA_DIR, {"ki": ("@admin",)})
    assert suggest.provider_for("ki.probe", get_user_model().objects.get(username="anna")) is None
    assert vorschlagen(anna).status_code in (403, 404)
    assert not gateway.requests
    write_rights(django_settings.DATA_DIR, {})


def test_anmelden_prueft_den_namen(monkeypatch):
    monkeypatch.setattr(suggest, "CONTEXTS", {})
    register_context("tickets.ticket", probe, module="tickets.ki", fields=("reply",))
    with pytest.raises(RegistryError):
        register_context("tickets.ticket", probe, module="tickets.ki", fields=("reply",))
    with pytest.raises(RegistryError):
        register_context("crm.organization", probe, module="tickets.ki", fields=("email",))
    with pytest.raises(RegistryError):
        register_context("tickets", probe, module="tickets.ki", fields=("reply",))
    with pytest.raises(RegistryError):
        register_context("tickets.andere", probe, module="tickets.ki", fields=())


def test_zu_langer_kontext_vorn_gekuerzt():
    assert suggest.clip("a" * 10 + "ENDE", 4) == "…\nENDE"
    assert suggest.clip("  kurz ") == "kurz"
