"""Zugänge mit Vaultwarden: Verbindung pruefen, waehlen, Adresse fuer „Neues Send“, aus heisst aus."""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module
from core.backend.platform.models import Connection
from core.backend.registry.state import ModuleState, write_state

from .client import test_connection as pruefe
from .models import VaultwardenSettings

VW = "https://vault.example.org"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def vaultwarden(monkeypatch):
    def antwort(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/config":
            return httpx.Response(200, json={"version": "2025.1.0", "server": {"name": "Vaultwarden"}})
        return httpx.Response(404)

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(antwort))


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


@pytest.fixture
def verbindung(db):
    return Connection.objects.create(kind="vaultwarden", label="Tresor", url=VW + "/")


def put(client, body):
    return client.put("/api/zugaenge/vaultwarden/settings", data=json.dumps(body), content_type="application/json")


def test_verbindung_erkennt_vaultwarden(vaultwarden, verbindung):
    ergebnis = pruefe(verbindung)
    assert ergebnis["ok"] and "2025.1.0" in ergebnis["detail"]


def test_andere_seite_ist_kein_vaultwarden(monkeypatch, verbindung):
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(lambda r: httpx.Response(200, text="<html>")))
    assert not pruefe(verbindung)["ok"]


def test_waehlen_und_adresse_fuer_send(admin, verbindung):
    assert admin.get("/api/zugaenge/vaultwarden/settings").json() == {"connection_id": "", "url": ""}
    antwort = put(admin, {"connection_id": str(verbindung.id)})
    assert antwort.status_code == 200
    assert antwort.json() == {"connection_id": str(verbindung.id), "url": VW}


def test_falsche_art_wird_abgelehnt(admin, db):
    fremd = Connection.objects.create(kind="n8n", label="n8n", url="https://n8n.example.org", secret="x")
    assert put(admin, {"connection_id": str(fremd.id)}).status_code == 400
    assert VaultwardenSettings.load().connection_id == ""


def test_ohne_freigabe_kein_zugang(client, db, verbindung):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/zugaenge/vaultwarden/settings").status_code == 403
    assert put(client, {"connection_id": str(verbindung.id)}).status_code == 403


def test_aus_heisst_aus(admin, settings, verbindung):
    """Abgeschaltet antworten Router und Verbindungsart nicht mehr."""
    from core.backend.platform import connections

    write_state(settings.DATA_DIR, ModuleState(("zugaenge",), frozenset({"zugaenge.vaultwarden"}), frozenset()))
    antwort = admin.get("/api/zugaenge/vaultwarden/settings")
    assert antwort.status_code == 404 and antwort["X-Modulstack-Module-Disabled"] == "zugaenge.vaultwarden"
    arten = [k["kind"] for k in admin.get("/api/connections").json().get("kinds", [])]
    assert "vaultwarden" not in arten


@pytest.fixture
def server_apps(monkeypatch):
    """Apps einer Quelle wie Libre Workspace: zwei Tresore, eine andere App."""
    from core.backend.registry import APP_SOURCES, AppSource

    apps = [
        {"id": "vw", "label": "Tresor", "url": VW + "/", "app_id": "vaultwarden"},
        {"id": "bw", "label": "Bitwarden (alt)", "url": "https://bitwarden.example.org"},
        {"id": "nc", "label": "Nextcloud", "url": "https://cloud.example.org", "app_id": "nextcloud"},
    ]
    monkeypatch.setitem(APP_SOURCES, "probe", AppSource(name="probe", module="core", list=lambda request: apps))


def test_gefunden_nur_tresore_und_ob_verbunden(admin, server_apps, verbindung):
    antwort = admin.get("/api/zugaenge/vaultwarden/found")
    assert antwort.status_code == 200
    assert antwort.json() == {"apps": [
        {"label": "Tresor", "url": VW, "connected": True},
        {"label": "Bitwarden (alt)", "url": "https://bitwarden.example.org", "connected": False},
    ]}


def test_gefunden_nur_fuer_administratoren(client, settings, server_apps, verbindung):
    """Wer Zugänge sieht, aber kein Administrator ist, erfährt nicht, welche Tresore auf dem Server laufen."""
    from django.contrib.auth.models import Group

    from core.backend.registry.access import write_access

    anna = get_user_model().objects.create_user("anna", password="geheim123")
    anna.groups.add(Group.objects.create(name="team"))
    write_access(settings.DATA_DIR, {"zugaenge": ("team",)})
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/zugaenge/vaultwarden/settings").status_code == 200
    assert client.get("/api/zugaenge/vaultwarden/found").status_code == 403
