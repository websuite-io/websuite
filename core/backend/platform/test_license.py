"""Die Lizenz bestaetigen: einmal je Installation, nur als Administrator, je Fassung."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform import license as lizenz


@pytest.fixture(autouse=True)
def ohne_bestaetigung(settings):
    """DATA_DIR gilt fuer die ganze Sitzung - keine Bestaetigung darf liegen bleiben."""
    lizenz.license_path(settings.DATA_DIR).unlink(missing_ok=True)
    yield
    lizenz.license_path(settings.DATA_DIR).unlink(missing_ok=True)


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)


def test_ohne_datei_nicht_bestaetigt(client, anna):
    client.login(username="anna", password="geheim123")
    body = client.get("/api/license").json()
    assert body["accepted"] is False
    assert body["version"] == lizenz.LICENSE_VERSION


def test_abgemeldet_weder_lesen_noch_bestaetigen(client, db):
    assert client.get("/api/license").status_code == 401
    assert client.post("/api/license/accept").status_code == 401


def test_nur_ein_administrator_bestaetigt(client, settings, anna, chefin):
    client.login(username="anna", password="geheim123")
    assert client.post("/api/license/accept").status_code == 403
    assert not lizenz.license_path(settings.DATA_DIR).exists()

    client.logout()
    client.login(username="chefin", password="geheim123")
    body = client.post("/api/license/accept").json()
    assert body["accepted"] is True
    assert body["accepted_by"] == "chefin"
    saved = json.loads(lizenz.license_path(settings.DATA_DIR).read_text())
    assert saved["version"] == lizenz.LICENSE_VERSION
    assert not lizenz.license_path(settings.DATA_DIR).with_suffix(".json.tmp").exists()


def test_eine_alte_fassung_gilt_nicht(settings, monkeypatch):
    lizenz.write_license(settings.DATA_DIR, {"version": "2000-01-01", "accepted_by": "x"})
    status = lizenz.license_status(settings.DATA_DIR)
    assert status["accepted"] is False
    assert status["accepted_version"] == "2000-01-01"


def test_kaputte_datei_heisst_neu_bestaetigen(settings):
    lizenz.license_path(settings.DATA_DIR).write_text("{kaputt")
    assert lizenz.license_status(settings.DATA_DIR)["accepted"] is False


def test_volltexte_aus_dem_repository(client, anna):
    client.login(username="anna", password="geheim123")
    response = client.get("/api/license/text/agpl")
    assert response.status_code == 200
    assert "GNU AFFERO GENERAL PUBLIC LICENSE" in response.content.decode()
    # Nur die Texte aus `legal` des Produkts - kein Weg zu anderen Dateien.
    assert client.get("/api/license/text/..%2Fsettings.py").status_code == 404
    assert client.get("/api/license/text/README.md").status_code == 404


def test_ohne_legal_nur_die_texte_des_core(client, anna, settings):
    """Die Zusaetze und die Markenrichtlinie gehoeren dem Produkt (`legal` in `product.json`)."""
    from dataclasses import replace

    settings.PRODUCT = replace(settings.PRODUCT, legal={})
    client.login(username="anna", password="geheim123")
    assert client.get("/api/license/text/agpl").status_code == 200
    assert client.get("/api/license/text/copyright").status_code == 200
    for name in ("terms", "trademarks", "commercial"):
        assert client.get(f"/api/license/text/{name}").status_code == 404, name


def test_der_stand_nennt_den_kanal(client, settings, django_user_model):
    """In einer Vorabversion warnt die Kurzfassung - dafuer kommt der Kanal mit."""
    django_user_model.objects.create_user("kanal", password="ein-langes-Passwort-17")
    client.login(username="kanal", password="ein-langes-Passwort-17")
    settings.CHANNEL = "beta"
    assert client.get("/api/license").json()["channel"] == "beta"
    settings.CHANNEL = ""
    assert client.get("/api/license").json()["channel"] == ""
