"""Uptime Kuma: Monitore lesen, zuordnen, auf der Seite „Gesundheit“ - und aus heisst aus.

Was das Modul mit den Monitoren macht (Ausfaelle), testet das Modul selbst (`test_outages.py`).
"""

import base64
import json
import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as outbound_client

from . import kuma

PASSWORD = "ein-langes-Passwort-17"
METRICS = """# HELP monitor_status Monitor Status (1 = UP, 0= DOWN, 2= PENDING, 3= MAINTENANCE)
# TYPE monitor_status gauge
monitor_status{monitor_name="Matrix",monitor_type="http",monitor_url="https://matrix.example.org",monitor_hostname="null",monitor_port="null"} 1
monitor_status{monitor_name="Mail \\"SMTP\\"",monitor_type="port",monitor_url="https://",monitor_hostname="mail.example.org",monitor_port="25"} 0
monitor_response_time{monitor_name="Matrix",monitor_type="http",monitor_url="https://matrix.example.org",monitor_hostname="null",monitor_port="null"} 123
"""


@pytest.fixture(autouse=True)
def kuma_server(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.host == "127.0.0.1":  # die Erweiterung auf dem Server von Libre Workspace
            return httpx.Response(200, json={"checked_at": "2026-10-27T10:00:00Z", "apps": [], "system": [], "server": None})
        if request.headers.get("Authorization") != "Basic " + base64.b64encode(b":kuma-key").decode():
            return httpx.Response(401, text="Unauthorized")
        return httpx.Response(200, text=METRICS)

    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return requests


def einrichten(apps=None):
    kuma.write_settings({"url": "https://kuma.example.org", "key": "kuma-key", "apps": apps or {"Matrix": "matrix"}})


def test_metrics_lesen_und_zuordnen():
    einrichten()
    rows = {m["name"]: m for m in kuma.monitors()}
    assert rows["Matrix"]["state"] == "up" and rows["Matrix"]["response_ms"] == 123 and rows["Matrix"]["app"] == "matrix"
    smtp = rows['Mail "SMTP"']
    assert (smtp["state"], smtp["url"], smtp["app"]) == ("down", "", "")


def test_ohne_einrichtung_keine_monitore(kuma_server):
    assert kuma.monitors() == []
    assert kuma_server == []


def test_falscher_schluessel_ohne_interna():
    kuma.write_settings({"url": "https://kuma.example.org", "key": "falsch", "apps": {}})
    with pytest.raises(kuma.KumaError) as exc:
        kuma.monitors()
    assert "kuma.example.org" not in str(exc.value)


def test_adressen():
    assert kuma.check_url("https://kuma.example.org/") == "https://kuma.example.org"
    assert kuma.check_url("http://127.0.0.1:3001") == "http://127.0.0.1:3001"
    for bad in ("http://kuma.example.org", "ftp://x", "https://u:p@kuma.example.org"):
        with pytest.raises(kuma.KumaError):
            kuma.check_url(bad)


def anmelden(client_):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True, is_superuser=True)
    assert client_.post("/api/auth/login", data=json.dumps({"username": "chefin", "password": PASSWORD}),
                        content_type="application/json").status_code == 200
    return client_


def test_einstellung_schluessel_nie_lesbar_neue_adresse_ohne_alten_schluessel(client, db):
    konto = anmelden(client)
    put = lambda body: konto.put("/api/libreworkspace/uptimekuma", data=json.dumps(body),  # noqa: E731
                                 content_type="application/json")
    assert put({"url": "https://kuma.example.org", "key": "kuma-key", "apps": {"Matrix": "matrix", "x": "../etc"}}).json() == {
        "url": "https://kuma.example.org", "has_key": True, "apps": {"Matrix": "matrix"}}
    assert "kuma-key" not in konto.get("/api/libreworkspace/uptimekuma").content.decode()
    assert konto.post("/api/libreworkspace/uptimekuma/test").json()["monitors"] == ['Mail "SMTP"', "Matrix"]
    assert put({"url": "https://anderer.example.org"}).json()["has_key"] is False
    assert put({"url": "http://kuma.example.org"}).status_code == 400


def test_monitore_auf_der_seite_und_aus_heisst_aus(client, db, settings, monkeypatch, kuma_server):
    from core.backend.registry.state import ModuleState, write_state

    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "lwms_test")
    einrichten()
    konto = anmelden(client)
    seite = konto.get("/api/libreworkspace/health").json()
    assert {m["name"]: m["app"] for m in seite["monitors"]} == {'Mail "SMTP"': "", "Matrix": "matrix"}

    # Aus heisst aus: keine Monitore mehr, kein Aufruf an Uptime Kuma.
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.uptimekuma"})))
    vorher = len([r for r in kuma_server if r.url.host == "kuma.example.org"])
    assert konto.get("/api/libreworkspace/health").json()["monitors"] == []
    assert len([r for r in kuma_server if r.url.host == "kuma.example.org"]) == vorher


def test_router_aus_heisst_aus(client, db, settings):
    from core.backend.registry.state import ModuleState, write_state

    konto = anmelden(client)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.uptimekuma"})))
    assert konto.get("/api/libreworkspace/uptimekuma").status_code == 404
