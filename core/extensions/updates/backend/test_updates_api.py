"""Einstellungen → Updates: Kanal, automatisch, Auftrag - nur fuer Administratoren."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.extensions.updates.backend import updates_api


@pytest.fixture(autouse=True)
def umgebung(settings, tmp_path, monkeypatch):
    settings.DATA_DIR = tmp_path / "data"
    settings.DATA_DIR.mkdir()
    settings.CHANNEL = "beta"
    settings.CONTAINER = ""
    monkeypatch.setattr(updates_api, "STATE_DIR", tmp_path / "state")
    monkeypatch.setattr(updates_api, "running_version", lambda: "v1.3.0-beta.17")
    monkeypatch.setattr(updates_api, "remote_tags",
                        lambda refresh=False: ["v1.2.0", "v1.3.0-beta.17", "v1.3.0-beta.18"])


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return client


def put(client, body):
    return client.put("/api/updates", data=json.dumps(body), content_type="application/json")


def test_uebersicht_aus_der_installation(admin):
    data = admin.get("/api/updates").json()
    assert (data["channel"], data["auto"]) == ("beta", True)
    assert (data["running"], data["latest"], data["newer"], data["waiting"]) == (
        "v1.3.0-beta.17", "v1.3.0-beta.18", True, False)
    assert data["managed"] is False and data["status"] is None


def test_wechsel_nach_release_wartet(admin, settings):
    data = put(admin, {"channel": "release", "auto": False}).json()
    assert (data["latest"], data["newer"], data["waiting"]) == ("v1.2.0", False, True)
    assert json.loads((settings.DATA_DIR / "update.json").read_text()) == {"channel": "release", "auto": False}


def test_unbekannter_kanal(admin):
    assert put(admin, {"channel": "nightly", "auto": True}).status_code == 400


def test_auftrag_nur_auf_einem_eingerichteten_server(admin, settings, tmp_path):
    assert admin.post("/api/updates/run").status_code == 409
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "status.json").write_text(json.dumps({"state": "done", "target": "v1.3.0-beta.18"}))
    assert admin.post("/api/updates/run").json() == {"requested": True}
    assert (settings.DATA_DIR / "update-request").exists()
    data = admin.get("/api/updates").json()
    assert data["managed"] and data["requested"] and data["status"]["state"] == "done"


def test_im_container_ist_ein_update_ein_neues_image(admin, settings, tmp_path):
    settings.CONTAINER = "WEBSUITE"
    assert admin.get("/api/updates").json()["container"] is True
    (tmp_path / "state").mkdir()
    response = admin.post("/api/updates/run")
    assert response.status_code == 409 and "Image" in response.json()["detail"]
    assert not (settings.DATA_DIR / "update-request").exists()


def test_normale_konten_nicht(client, db, settings):
    get_user_model().objects.create_user("anna", password="Richtig-2026-x")
    assert client.login(username="anna", password="Richtig-2026-x")
    assert client.get("/api/updates").status_code == 403
    assert put(client, {"channel": "alpha", "auto": True}).status_code == 403
    assert client.post("/api/updates/run").status_code == 403
    assert not (settings.DATA_DIR / "update.json").exists()


def test_kern_wartet_auf_module(settings, tmp_path):
    """Laesst ein installiertes Modul die neue Core-Version nicht zu, steht `hold` in update.json."""
    import json

    from dataclasses import replace

    from core.backend.registry.activation import ModuleSpec

    settings.DATA_DIR = tmp_path
    # Ein erfundenes Modul, das den Core 2 noch nicht zulaesst - der Core prueft sich ohne echte Module.
    probe = ModuleSpec(name="probe", version="0.1.0", requires_core=">=1.0,<2.0")
    settings.PRODUCT = replace(settings.PRODUCT, modules=(probe,))
    assert updates_api.blocking_modules("v1.4.0") == []
    gebremst = updates_api.blocking_modules("v2.0.0")
    assert gebremst and all(m["requires_core"] for m in gebremst)
    assert updates_api.refresh_hold("v2.0.0", "v1.3.0") and json.loads((tmp_path / "update.json").read_text())["hold"] is True
    assert updates_api.refresh_hold("v1.4.0", "v1.3.0") == []
    assert json.loads((tmp_path / "update.json").read_text())["hold"] is False
    # Nichts Neueres im Kanal: nichts haelt an.
    assert updates_api.refresh_hold("v2.0.0", "v2.0.0") == []


# --- Eine Erweiterung des Core: aus heisst aus (core.updates) ------------------------------------


def test_aus_heisst_aus(admin, settings):
    """Aus: keine Updates aus der App - aber der Kanal je Modul (Store) bleibt lesbar (Core)."""
    from core.backend.platform.update_state import module_channels, set_module_channel
    from core.backend.registry import SCHEDULES
    from core.backend.registry.state import ModuleState, is_enabled, write_state

    assert admin.get("/api/updates").status_code == 200
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset({"core.updates"})))
    assert admin.get("/api/updates").status_code == 404
    assert admin.post("/api/updates/run", data="{}", content_type="application/json").status_code == 404
    assert SCHEDULES["core.updates.hold"].module == "core.updates" and not is_enabled("core.updates")
    set_module_channel("crm", "beta")
    assert module_channels() == {"crm": "beta"}
