"""App-Vorlagen: ein Modul meldet eine Compose-Datei an, ein anderes installiert sie (`app_templates.py`)."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.registry import AppInstallError, AppTemplate


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def vorlage(tmp_path, monkeypatch):
    compose = tmp_path / "docker-compose.yml"
    compose.write_text("services:\n  app:\n    environment:\n      A: __SECRET_KEY__\n      B: __SECRET_KEY__\n"
                       "      C: __SECRET_DB__\n      D: https://probe.${DOMAIN}\n", encoding="utf-8")
    template = AppTemplate(id="probe", name="Probe", compose=compose, subdomain="probe", port=12999, ram_mb=512,
                           module="core")
    monkeypatch.setitem(registry.APP_TEMPLATES, "probe", template)
    return template


class FakeInstaller:
    def __init__(self):
        self.specs = []
        self.current = "missing"
        self.refuse = None

    def install(self, spec):
        if self.refuse and not spec["force"]:
            raise self.refuse
        self.specs.append(spec)
        self.current = "installing"
        return {"task": {"id": "t1"}}

    def state(self, app_id):
        return self.current


@pytest.fixture
def installer(monkeypatch):
    from core.backend.platform import app_templates

    fake = FakeInstaller()
    monkeypatch.setattr(app_templates, "APP_INSTALLERS", {"probe": registry.AppInstaller(
        name="probe", install=fake.install, state=fake.state, module="core")})
    return fake


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def install(client, force=False):
    return client.post("/api/apps/templates/probe/install", data=json.dumps({"force": force}),
                       content_type="application/json")


def test_ohne_installer_nicht_installierbar(admin, vorlage, monkeypatch):
    from core.backend.platform import app_templates

    monkeypatch.setattr(app_templates, "APP_INSTALLERS", {})
    assert admin.get("/api/apps/templates/probe").json() == {"id": "probe", "installer": False, "state": "missing"}
    assert install(admin).status_code == 409


def test_installieren_mit_neuen_geheimnissen(admin, vorlage, installer):
    response = install(admin)
    assert response.status_code == 200, response.content
    assert response.json()["state"] == "installing" and response.json()["task"] == {"id": "t1"}
    [spec] = installer.specs
    assert spec["id"] == "probe" and spec["subdomain"] == "probe" and spec["port"] == 12999 and spec["ram_mb"] == 512
    compose = spec["compose"]
    assert "__SECRET" not in compose and "${DOMAIN}" in compose  # die Domain setzt der Server
    values = dict(line.strip().split(": ", 1) for line in compose.splitlines() if line.strip()[:2] in ("A:", "B:", "C:"))
    assert values["A"] == values["B"] != values["C"] and len(values["A"]) == 32

    # Eine zweite Installation bekommt andere Geheimnisse.
    install(admin)
    assert installer.specs[1]["compose"] != compose


def test_knappe_hardware_fragt_nach(admin, vorlage, installer):
    installer.refuse = AppInstallError("Zu wenig Platz.", code="hardware")
    response = install(admin)
    assert response.status_code == 409 and response.json() == {"detail": "Zu wenig Platz.", "code": "hardware"}
    assert install(admin, force=True).status_code == 200


def test_nur_admins_und_frisch_angemeldet(client, db, vorlage, installer):
    from core.backend.accounts.reauth import SESSION_KEY

    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/apps/templates/probe").status_code == 403
    assert install(client).status_code == 403

    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = install(client)
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert installer.specs == []
