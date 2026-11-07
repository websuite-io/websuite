"""
Die Projekt-Liste ueber `/api/db` mit gleich vielen Abfragen, egal wie viele Zeilen (Core 1.3.8,
Leistungstest): die Organisation am Projekt kommt gebuendelt - mit denselben Werten wie vorher.
"""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.backend import registry
from core.backend.database import db_api
from core.backend.database.actor import acting_as

from .models import Project

PASSWORD = "Richtig-2026-x"


@pytest.fixture
def anna(db, client):
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    return user


def anlegen(user, n, start=0):
    Organization = apps.get_model("crm", "Organization")
    with acting_as(user):
        for i in range(start, start + n):
            org = Organization.objects.create(user=user, name=f"Firma {i:03}")
            Project.objects.create(user=user, name=f"Webseite {i:03}", organization=org, status="active")


@pytest.mark.parametrize("path", [
    "/api/db/projekte_projects?count=exact&status=eq.active&order=due_date&limit=50",
    "/api/db/projekte_projects?count=exact&q=Webseite&order=name&limit=50",
])
def test_zehnmal_so_viele_projekte_gleich_viele_abfragen(client, anna, path):
    anlegen(anna, 3)
    client.get(path)  # Zwischenspeicher fuellen
    counts = []
    for n, start in ((0, 3), (27, 3)):
        anlegen(anna, n, start)
        with CaptureQueriesContext(connection) as captured:
            response = client.get(path)
        assert response.status_code == 200, response.content
        counts.append(len(captured))
    assert len(response.json()) == 30
    assert counts[0] == counts[1] and counts[1] <= 15, counts


def test_dieselben_werte_wie_je_zeile(client, anna):
    anlegen(anna, 3)
    rows = sorted(client.get("/api/db/projekte_projects").json(), key=lambda r: r["id"])
    table = registry.TABLES["projekte_projects"]
    vorher = sorted((db_api.serialize(p, table) for p in db_api.base_queryset(table, anna)), key=lambda r: r["id"])
    assert [{k: r[k] for k in v} for r, v in zip(rows, vorher)] == vorher
    assert {(r["name"], r["organization_name"]) for r in rows} == {
        ("Webseite 000", "Firma 000"), ("Webseite 001", "Firma 001"), ("Webseite 002", "Firma 002")}
