"""
Listen des CRM ueber `/api/db` mit gleich vielen Abfragen, egal wie viele Zeilen (Core 1.3.8, Leistungstest):
verknuepfte Spalten (`organization_name` am Kontakt, `contact_*` an der Organisation) kommen in einer Abfrage, nicht
einer je Zeile - und es wird dabei nichts sichtbar, was vorher nicht sichtbar war (Unternehmen, Papierkorb,
Spalten-Rechte).
"""

import dataclasses

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.backend import registry
from core.backend.database import companies, db_api
from core.backend.database.actor import acting_as
from core.backend.platform.models import Company, CompanyMember

from . import states
from .models import Contact, Organization

PASSWORD = "Richtig-2026-x"
MAX_QUERIES = 15


@pytest.fixture
def anna(db, client):
    states.forget()
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    yield user
    states.forget()


def anlegen(user, n, start=0):
    with acting_as(user):
        for i in range(start, start + n):
            org = Organization.objects.create(user=user, name=f"Firma {i:03}")
            kontakt = Contact.objects.create(user=user, organization=org, last_name=f"Name {i:03}")
            # Der Ansprechpartner - ohne Eintrag in der Chronik.
            Organization.objects.filter(pk=org.pk).update(contact=kontakt)


def abfragen(client, path):
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path)
    assert response.status_code == 200, response.content
    return len(captured), response.json()


@pytest.mark.parametrize("path", [
    "/api/db/crm_contacts?order=last_name&limit=500",
    "/api/db/crm_organizations?select=*&order=name&limit=500&count=exact",
    "/api/db/crm_organizations?select=id,name,contact_last_name&order=name",
    "/api/db/crm_contacts?q=Name&order=last_name&limit=50&count=exact",
])
def test_zehnmal_so_viele_zeilen_gleich_viele_abfragen(client, anna, path):
    anlegen(anna, 3)
    client.get(path)  # Zwischenspeicher (Rechte, Module, Unternehmen) fuellen
    wenige, rows = abfragen(client, path)
    anlegen(anna, 27, start=3)
    viele, rows = abfragen(client, path)
    assert len(rows) == 30
    assert viele == wenige and viele <= MAX_QUERIES, (wenige, viele)


def test_die_verknuepften_werte_stimmen(client, anna):
    anlegen(anna, 2)
    kontakte = client.get("/api/db/crm_contacts?order=last_name").json()
    assert [(k["last_name"], k["organization_name"]) for k in kontakte] == [
        ("Name 000", "Firma 000"), ("Name 001", "Firma 001")]
    org = client.get("/api/db/crm_organizations?order=name").json()[0]
    assert (org["name"], org["contact_last_name"]) == ("Firma 000", "Name 000")


def je_zeile(table_name, user):
    """Wie vorher: jede Zeile einzeln ausgeben, die Verknuepfung am Objekt nachgeladen (`resolve`)."""
    table = registry.TABLES[table_name]
    rows = list(db_api.base_queryset(table, user).order_by("pk"))
    return sorted((db_api.serialize(row, table) for row in rows), key=lambda r: r["id"])


@pytest.mark.parametrize("table_name", ["crm_contacts", "crm_followups", "crm_activities"])
def test_dieselben_werte_wie_je_zeile(client, anna, table_name):
    anlegen(anna, 4)
    # Eine Organisation im Papierkorb: ihre Kontakte gehen mit.
    with acting_as(anna):
        Organization.objects.get(name="Firma 001").delete()
    rows = sorted(client.get(f"/api/db/{table_name}").json(), key=lambda r: r["id"])
    vorher = je_zeile(table_name, anna)
    assert [{k: r[k] for k in v} for r, v in zip(rows, vorher)] == vorher
    if table_name == "crm_contacts":
        assert "Name 001" not in {r["last_name"] for r in rows}


def test_fremdes_unternehmen_bleibt_unsichtbar(client, db):
    """Getrennte Kartei: die Kontakte der anderen Firma kommen auch gebuendelt nicht mit."""
    states.forget()
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        Contact.objects.create(user=anna, organization=acme, last_name="Weiß")
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        Contact.objects.create(user=cora, organization=moto, last_name="Rad")
    states.set_mode("separate")
    try:
        assert client.login(username="cora", password=PASSWORD)
        rows = client.get("/api/db/crm_contacts").json()
        assert [(r["last_name"], r["organization_name"]) for r in rows] == [("Rad", "Moto GmbH")]
    finally:
        states.forget()


def test_spalten_rechte_gelten_weiter(client, anna, monkeypatch):
    anlegen(anna, 2)
    table = registry.TABLES["crm_contacts"]
    monkeypatch.setitem(registry.TABLES, "crm_contacts", dataclasses.replace(
        table, read_rights={"organization_name": "probe.geheim"}))
    rows = client.get("/api/db/crm_contacts").json()
    assert rows and all(r["organization_name"] is None for r in rows)
    assert client.get("/api/db/crm_contacts?order=organization_name").status_code == 403
