"""Libre Workspace installiert App-Vorlagen der Module als eigene App - gegen eine nachgebaute Erweiterung."""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module

KEY = "lwms_test"


class Erweiterung:
    """`POST /apps/` legt eine eigene App an, `POST /apps/<id>/action/` stellt sie in die Warteschlange."""

    def __init__(self):
        self.apps = {}
        self.created = []
        self.actions = []
        self.hardware = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("Authorization") != f"Bearer {KEY}":
            return httpx.Response(401, json={"detail": "Falscher Schlüssel."})
        path, method = request.url.path.removeprefix("/api/v2/"), request.method
        body = json.loads(request.content) if request.content else None
        if path == "apps/" and method == "POST":
            if body["id"] in self.apps:
                return httpx.Response(400, json={"error": {"code": "validation_failed",
                                                           "fields": {"id": ["Diese Kennung ist schon vergeben."]}}})
            self.created.append(body)
            self.apps[body["id"]] = {"id": body["id"], "installed": False, "busy": False, "task": None}
            return httpx.Response(201, json={"app": self.apps[body["id"]]})
        app_id = path.split("/")[1] if path.startswith("apps/") else ""
        if app_id not in self.apps:
            return httpx.Response(404, json={"error": {"code": "not_found"}})
        if path == f"apps/{app_id}/" and method == "GET":
            return httpx.Response(200, json=self.apps[app_id])
        if path == f"apps/{app_id}/action/":
            if self.hardware and not body.get("force"):
                return httpx.Response(409, json={"error": {"code": "hardware_insufficient", "detail": "zu klein"}})
            self.actions.append(body)
            self.apps[app_id].update(busy=True, task={"id": "t1", "status": "queued"})
            return httpx.Response(202, json={"app_id": app_id, "action": "install", "task": {"id": "t1"}})
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def ohne_verbindungsdatei(settings):
    from modules.libreworkspace.backend.connection import connection_path

    connection_path(settings.DATA_DIR).unlink(missing_ok=True)
    yield
    connection_path(settings.DATA_DIR).unlink(missing_ok=True)


@pytest.fixture
def erweiterung(monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    e = Erweiterung()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(e.handler))
    monkeypatch.setattr(client_module, "BACKOFF", (0, 0))
    return e


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def install(client, template="activepieces", force=False):
    return client.post(f"/api/apps/templates/{template}/install", data=json.dumps({"force": force}),
                       content_type="application/json")


def test_vorlage_wird_eigene_app_und_installiert(admin, erweiterung):
    assert admin.get("/api/apps/templates/activepieces").json() == {
        "id": "activepieces", "installer": True, "state": "missing"}

    response = install(admin)
    assert response.status_code == 200, response.content
    assert response.json()["state"] == "installing"
    [created] = erweiterung.created
    assert created["id"] == "activepieces" and created["source"] == "compose" and created["expose"] is True
    assert created["subdomain"] == "activepieces" and created["author"] == "WebSuite"
    assert "__SECRET" not in created["compose"].split("services:", 1)[1]
    assert erweiterung.actions == [{"action": "install", "force": False}]

    erweiterung.apps["activepieces"].update(installed=True, busy=False, task=None)
    assert admin.get("/api/apps/templates/activepieces").json()["state"] == "installed"
    assert install(admin).status_code == 409  # schon da


def test_nach_gescheiterter_installation_nur_neu_installieren(admin, erweiterung):
    """Die eigene App gibt es schon (die erste Installation scheiterte) - nicht noch einmal anlegen."""
    erweiterung.apps["n8n"] = {"id": "n8n", "installed": False, "busy": False, "task": None}
    assert install(admin, "n8n").status_code == 200
    assert erweiterung.created == [] and erweiterung.actions == [{"action": "install", "force": False}]


def test_knappe_hardware(admin, erweiterung):
    erweiterung.hardware = True
    response = install(admin)
    assert response.status_code == 409 and response.json()["code"] == "hardware"
    assert install(admin, force=True).status_code == 200
    assert erweiterung.actions == [{"action": "install", "force": True}]


def test_ohne_verbindung_zu_libre_workspace(admin, monkeypatch, db):
    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY", raising=False)
    state = admin.get("/api/apps/templates/activepieces").json()
    assert state["installer"] is False and "nicht eingerichtet" in state["error"]  # kein Knopf
    response = install(admin)
    assert response.status_code == 503 and "nicht eingerichtet" in response.json()["detail"]


def test_libre_workspace_aus_kein_installer(admin, erweiterung):
    assert admin.post("/api/modules/libreworkspace/disable", data="{}",
                      content_type="application/json").status_code == 200
    assert admin.get("/api/apps/templates/activepieces").json()["installer"] is False
    assert erweiterung.created == []
