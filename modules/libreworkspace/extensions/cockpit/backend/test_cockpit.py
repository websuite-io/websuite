"""Cockpit: Adresse nur https, frisch angemeldet, Zustand ueber die Erweiterung - und aus heisst aus."""

import json
import time

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client

from . import cockpit

PASSWORD = "ein-langes-Passwort-17"
STATE = {"installed": True, "active": True, "listening": True, "pcp": {"pmcd": True, "pmlogger": True, "pmproxy": None}}


@pytest.fixture(autouse=True)
def erweiterung(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "lwms_test")
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v2/health/cockpit/":
            return httpx.Response(200, json=STATE)
        return httpx.Response(404, text="x")

    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return requests


def anmelden(client, staff=True):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=staff, is_superuser=staff)
    assert client.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                       content_type="application/json").status_code == 200
    return client


def put(konto, body):
    return konto.put("/api/libreworkspace/cockpit", data=json.dumps(body), content_type="application/json")


def test_adressen():
    assert cockpit.check_url("https://cockpit.example.org/") == "https://cockpit.example.org"
    assert cockpit.check_url("https://cockpit.example.org:9443/cockpit/") == "https://cockpit.example.org:9443/cockpit"
    assert cockpit.check_url("") == ""
    for bad in ("http://cockpit.example.org", "javascript:alert(1)", "https://root:pw@cockpit.example.org",
                "https://cockpit.example.org/?x=1", "https://cockpit.example.org/#a", "https:///x",
                "https://cock pit.example.org", "https://x.org:99999", "https://" + "a" * 300 + ".org"):
        with pytest.raises(cockpit.CockpitError):
            cockpit.check_url(bad)


def test_speichern_und_zustand(client, db, erweiterung):
    konto = anmelden(client)
    antwort = put(konto, {"url": "https://cockpit.example.org/", "password": "geheim"})
    assert antwort.status_code == 200
    assert antwort.json()["url"] == "https://cockpit.example.org"
    body = konto.get("/api/libreworkspace/cockpit").json()
    assert body["state"] == STATE and body["state_error"] == ""
    # Keine Zugangsdaten gespeichert - nur die Adresse.
    gespeichert = json.loads((cockpit._file()).read_text())
    assert gespeichert == {"url": "https://cockpit.example.org"}
    assert put(konto, {"url": "http://cockpit.example.org"}).status_code == 400
    assert put(konto, {"url": ""}).json()["url"] == ""
    assert {r.method for r in erweiterung} == {"GET"}


def test_aendern_braucht_frische_anmeldung_und_admin(client, db):
    konto = anmelden(client)
    session = konto.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()
    assert put(konto, {"url": "https://cockpit.example.org"}).json()["code"] == "reauth_required"
    assert cockpit.read_settings()["url"] == ""


def test_normale_konten_nicht(client, db, erweiterung):
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/cockpit").status_code == 403
    assert put(konto, {"url": "https://cockpit.example.org"}).status_code == 403
    assert erweiterung == []


def test_alte_erweiterung_ohne_interna(client, db, monkeypatch):
    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(lambda r: httpx.Response(404, text="x")))
    body = anmelden(client).get("/api/libreworkspace/cockpit").json()
    assert body["state"] is None and "aktualisieren" in body["state_error"]
    assert "127.0.0.1" not in body["state_error"]


def test_kaputte_datei():
    cockpit._file().write_text('{"url": "javascript:alert(1)"}')
    assert cockpit.read_settings() == {"url": ""}
    cockpit._file().write_text("kein json")
    assert cockpit.read_settings() == {"url": ""}


def test_router_aus_heisst_aus(client, db, settings, erweiterung):
    from core.backend.registry.state import ModuleState, write_state

    konto = anmelden(client)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.cockpit"})))
    assert konto.get("/api/libreworkspace/cockpit").status_code == 404
    assert put(konto, {"url": "https://cockpit.example.org"}).status_code == 404
    assert erweiterung == []


def test_nur_mit_sitzung():
    from core.backend.platform.test_security_contract import session_only_paths

    assert any("/api/libreworkspace/cockpit".startswith(p) for p in session_only_paths())
