"""
Die Seitenleiste „Verbindungen“ der Projektseite: der Nextcloud-Ordner des Kunden
(`GET /api/projekte/projects/{id}/folder`) - aus `crm/public` (`organization_folder`), nur fuer ein Projekt,
das man sehen darf, und nur, wenn man die Organisation sehen darf. Ohne Ordner oder mit abgeschaltetem
`crm.nextcloud` `null` (das prueft `organization_folder` selbst; hier ersetzt).
"""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as

from . import api
from .models import Project

PASSWORD = "Richtig-2026-x"


@pytest.fixture
def welt(db, client, monkeypatch):
    anna = get_user_model().objects.create_user("anna", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme")
        web = Project.objects.create(user=anna, name="Webseite", organization=acme)
        lose = Project.objects.create(user=anna, name="Intern")
    gefragt = []

    def ordner(organization_id):
        gefragt.append(str(organization_id))
        if str(organization_id) == str(acme.pk):
            return {"connection_id": "c", "path": "/Kunden/Acme", "url": "https://cloud.example/index.php/apps/files/?dir=/Kunden/Acme"}
        return None

    monkeypatch.setattr(api, "organization_folder", ordner)
    client.login(username="anna", password=PASSWORD)
    return {"acme": acme, "web": web, "lose": lose, "gefragt": gefragt}


def test_ordner_des_kunden(client, welt):
    body = client.get(f"/api/projekte/projects/{welt['web'].pk}/folder").json()
    assert body == {"folder": {"path": "/Kunden/Acme", "url": "https://cloud.example/index.php/apps/files/?dir=/Kunden/Acme"}}


def test_ohne_organisation_kein_ordner(client, welt):
    assert client.get(f"/api/projekte/projects/{welt['lose'].pk}/folder").json() == {"folder": None}
    assert welt["gefragt"] == []


def test_unbekanntes_projekt_404_und_ohne_anmeldung_401(client, welt):
    assert client.get("/api/projekte/projects/00000000-0000-0000-0000-000000000000/folder").status_code == 404
    assert client.get("/api/projekte/projects/kaputt/folder").status_code == 404
    client.logout()
    assert client.get(f"/api/projekte/projects/{welt['web'].pk}/folder").status_code == 401


def test_organisation_nicht_sichtbar_kein_ordner(client, welt, monkeypatch):
    """Wer die Organisation nicht sehen darf, bekommt das Projekt, aber nicht ihren Ordner."""
    echt = api._row

    def ohne_crm(request, table, pk, message, *, write=True):
        if table == "crm_organizations":
            raise api.HttpError(403, "nein")
        return echt(request, table, pk, message, write=write)

    monkeypatch.setattr(api, "_row", ohne_crm)
    assert client.get(f"/api/projekte/projects/{welt['web'].pk}/folder").json() == {"folder": None}
    assert welt["gefragt"] == []
