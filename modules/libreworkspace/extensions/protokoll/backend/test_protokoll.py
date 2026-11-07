"""Protokoll: nur Administratoren, immer frisch angemeldet, nur lesend, Eingaben geprueft - aus heisst aus."""

import json
import time

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture(autouse=True)
def erweiterung(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "lwms_test")
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        path = request.url.path
        if path == "/api/v2/protocol/logins/":
            return httpx.Response(200, json={"available": True, "logins": [{"via": "ssh", "user": "admin"}]})
        if path == "/api/v2/protocol/commands/":
            return httpx.Response(200, json={"available": True, "commands": []})
        if path == "/api/v2/protocol/sessions/00/00/01/":
            return httpx.Response(200, json={"id": "00/00/01", "text": "ls\n", "truncated": False})
        if path == "/api/v2/protocol/status/":
            return httpx.Response(200, json={"audit": True, "locked": True})
        return httpx.Response(404, text="x")

    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return requests


def anmelden(client, staff=True):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=staff, is_superuser=staff)
    assert client.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                       content_type="application/json").status_code == 200
    return client


def test_lesen_mit_geprueften_eingaben(client, db, erweiterung):
    konto = anmelden(client)
    assert konto.get("/api/libreworkspace/protokoll/logins?range=week&user=admin").json()["logins"][0]["user"] == "admin"
    assert erweiterung[-1].url.params["range"] == "week" and erweiterung[-1].url.params["user"] == "admin"
    konto.get("/api/libreworkspace/protokoll/commands?range=bogus&user=x;rm&kind=evil")
    params = erweiterung[-1].url.params
    assert params["range"] == "today" and "user" not in params and "kind" not in params
    assert konto.get("/api/libreworkspace/protokoll/sessions/00/00/01").json()["text"] == "ls\n"
    assert konto.get("/api/libreworkspace/protokoll/status").json()["locked"] is True
    assert {r.method for r in erweiterung} == {"GET"}


def test_kennung_der_sitzung_geprueft(client, db, erweiterung):
    konto = anmelden(client)
    vorher = len(erweiterung)
    for bad in ("..%2F..%2Fetc", "a/../b", "x%00", "-h"):
        assert konto.get(f"/api/libreworkspace/protokoll/sessions/{bad}").status_code == 404, bad
    assert len(erweiterung) == vorher


def test_immer_frisch_angemeldet(client, db, erweiterung):
    konto = anmelden(client)
    session = konto.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()
    for path in ("status", "logins", "commands", "sessions", "sessions/000001"):
        assert konto.get(f"/api/libreworkspace/protokoll/{path}").json()["code"] == "reauth_required", path
    assert erweiterung == []


def test_normale_konten_nicht(client, db, erweiterung):
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/protokoll/logins").status_code == 403
    assert erweiterung == []


def test_alte_erweiterung(client, db):
    antwort = anmelden(client).get("/api/libreworkspace/protokoll/sessions")
    assert antwort.status_code == 404 and "aktualisieren" in antwort.json()["detail"]


def test_router_aus_heisst_aus(client, db, settings, erweiterung):
    from core.backend.registry.state import ModuleState, write_state

    konto = anmelden(client)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.protokoll"})))
    assert konto.get("/api/libreworkspace/protokoll/logins").status_code == 404
    assert erweiterung == []


def test_nur_mit_sitzung():
    from core.backend.platform.test_security_contract import session_only_paths

    assert any("/api/libreworkspace/protokoll".startswith(p) for p in session_only_paths())
