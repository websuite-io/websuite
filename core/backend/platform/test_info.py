"""Die Info-Seite zeigt, was wirklich geladen ist."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry.activation import core_version, installed_extensions


@pytest.fixture
def signed_in(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    return client


def test_info_nennt_kern_produkt_und_module(signed_in, settings):
    body = signed_in.get("/api/info").json()
    assert body["core"]["version"] == core_version()
    assert body["product"]["name"] == settings.PRODUCT.name
    names = [m["name"] for m in body["modules"]]
    assert names == [spec.name for spec in settings.PRODUCT.modules]
    for first in body["modules"][:1]:  # ein Produkt ohne Module (`starter`) hat keines
        assert {"version", "requires_core", "depends_on", "extensions", "label"} <= set(first)
    assert body["runtime"]["django"]


def test_info_nennt_die_version_mit_stufe(signed_in, monkeypatch):
    from core.backend.platform import info

    monkeypatch.setattr(info, "installed_release", lambda: "1.3.0-beta.18")
    body = signed_in.get("/api/info").json()
    assert body["core"] == {"version": core_version(), "release": "1.3.0-beta.18", "homepage": "https://modulstack.app"}


def test_info_nennt_den_kanal(signed_in, settings):
    assert signed_in.get("/api/info").json()["channel"] == settings.CHANNEL
    settings.CHANNEL = "beta"
    assert signed_in.get("/api/info").json()["channel"] == "beta"


def test_info_nur_mit_anmeldung(client, db):
    assert client.get("/api/info").status_code == 401


def test_erweiterungen_werden_aus_dem_ordner_gelesen(tmp_path):
    folder = tmp_path / "modules" / "crm" / "extensions"
    (folder / "nocodb").mkdir(parents=True)
    (folder / "nocodb" / "extension.json").write_text(json.dumps({"name": "nocodb", "version": "0.2.0", "label": "NocoDB"}))
    (folder / "kaputt").mkdir()
    (folder / "kaputt" / "extension.json").write_text("{nicht json")
    found = installed_extensions("crm", root=tmp_path)
    assert {"name": "nocodb", "id": "crm.nocodb", "version": "0.2.0", "label": "NocoDB", "summary": "",
            "label_en": "", "summary_en": "",
            "depends_on": [], "stage": "release", "tested_core": "", "tested_module": "", "demo_only": False, "preview": False} in found
    assert any(e["name"] == "kaputt" and e.get("error") for e in found)
    assert installed_extensions("gibtsnicht", root=tmp_path) == []


def test_health_ohne_anmeldung_und_ohne_datenbank(client):
    # Kein `db`-Fixture: der Endpunkt darf die Datenbank nicht anfassen.
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_node_vom_server_oder_leer(monkeypatch):
    """Node wird jedes Mal gefragt - fehlt es, steht `None` da statt eines Fehlers."""
    from core.backend.platform import info

    monkeypatch.setattr(info.shutil, "which", lambda name: None)
    assert info.node_version() is None

    class Lauf:
        stdout = "v22.11.0\n"

    monkeypatch.setattr(info.shutil, "which", lambda name: "/usr/bin/node")
    monkeypatch.setattr(info.subprocess, "run", lambda *a, **k: Lauf())
    assert info.node_version() == "22.11.0"


def test_info_sagt_ob_die_app_im_container_laeuft(signed_in, settings):
    settings.CONTAINER = ""
    assert signed_in.get("/api/info").json()["runtime"]["container"] == ""
    settings.CONTAINER = "WEBSUITE"
    assert signed_in.get("/api/info").json()["runtime"]["container"] == "WEBSUITE"
