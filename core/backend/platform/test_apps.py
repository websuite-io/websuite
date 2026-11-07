"""`/api/apps`: eingetragene Apps und Apps aus Quellen der Module - Verbindungen sind keine."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry import APP_SOURCES, AppSource

from .models import Connection

PASSWORD = "geheim123"


@pytest.fixture
def netz(monkeypatch, settings, tmp_path):
    """Kein echtes Netz: jede Seite antwortet leer und erlaubt den Rahmen."""
    import httpx

    from core.backend.outbound import client as client_module

    settings.DATA_DIR = tmp_path
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(
        lambda request: httpx.Response(200, html="<title>Seite</title>")))


def login(client, staff: bool):
    get_user_model().objects.create_user("u", password=PASSWORD, is_staff=staff)
    client.login(username="u", password=PASSWORD)
    return client


def test_verbindungen_sind_keine_apps(client, db):
    # ERPNext, Umami, NocoDB … stehen hinter Modulen, die nach ihrer Aufgabe heissen.
    login(client, staff=False)
    Connection.objects.create(kind="erpnext", label="ERPNext", url="https://erp.example")
    assert client.get("/api/apps").json()["apps"] == []


def test_eingetragene_app_anlegen_aendern_loeschen(client, db, netz):
    login(client, staff=True)
    falsch = json.dumps({"label": "Böse", "url": "javascript:alert(1)"})
    assert client.post("/api/apps/links", data=falsch, content_type="application/json").status_code == 400
    body = json.dumps({"label": "Bitwarden", "url": "https://vault.example", "icon": "Star", "shared": True})
    apps = client.post("/api/apps/links", data=body, content_type="application/json").json()["apps"]
    assert apps[0]["label"] == "Bitwarden" and apps[0]["origin"] == "link" and apps[0]["in_window"] is True
    assert apps[0]["shared"] is True and apps[0]["can_edit"] is True
    link_id = apps[0]["id"].split(".", 1)[1]
    apps = client.put(f"/api/apps/links/{link_id}", data=json.dumps({"label": "Tresor"}),
                      content_type="application/json").json()["apps"]
    assert apps[0]["label"] == "Tresor"
    assert client.delete(f"/api/apps/links/{link_id}").json()["apps"] == []
    assert client.delete(f"/api/apps/links/{link_id}").status_code == 404


def test_quellen_der_module(client, db, monkeypatch):
    login(client, staff=False)

    def kaputt(request):
        raise RuntimeError("weg")

    monkeypatch.setitem(APP_SOURCES, "probe", AppSource(name="probe", module="core", list=lambda request: [
        {"id": 7, "label": "Matrix", "url": "https://matrix.example", "image": "/logo.png", "in_window": True,
         "state": "failed", "app_id": "Matrix<x>"},
        {"id": 9, "label": "Komisch", "url": "https://k.example", "state": "<b>"},
        {"id": 8, "label": "Ohne Adresse", "url": ""},
        {"id": 10, "label": "Skript", "url": "javascript:alert(1)"},  # nie als App
    ]))
    monkeypatch.setitem(APP_SOURCES, "kaputt", AppSource(name="kaputt", module="core", list=kaputt))
    apps = client.get("/api/apps").json()["apps"]
    assert [(a["id"], a["origin"], a["image"], a["state"]) for a in apps] == [
        ("probe.7", "probe", "/logo.png", "failed"), ("probe.9", "probe", "", "")]
    assert [a["app_id"] for a in apps] == ["matrixx", ""]  # klein, nur harmlose Zeichen
