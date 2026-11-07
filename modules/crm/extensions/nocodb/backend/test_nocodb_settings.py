"""NocoDB in den CRM-Einstellungen: Verbindung aus dem Core, Tabellen, Abgleich im Hintergrund."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import Connection

from . import api, nocodb, nocodb_config

FOUND = [
    {"id": "mPeople", "title": "Organisationen", "columns": [{"title": "Name", "type": "SingleLineText"}], "rows": 3},
    {"id": "mSales", "title": "Sales", "columns": [{"title": "Preis", "type": "Number"}], "rows": 2},
]


@pytest.fixture(autouse=True)
def daten(settings, tmp_path, monkeypatch):
    settings.DATA_DIR = tmp_path
    monkeypatch.delenv("MODULSTACK_NOCODB_TOKEN", raising=False)
    monkeypatch.setattr(nocodb, "discover", lambda cfg: [dict(t) for t in FOUND])


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


@pytest.fixture
def verbindung(db):
    return Connection.objects.create(kind="nocodb", label="NocoDB", url="https://data.example.org", secret="tok")


def put(client, body):
    return client.put("/api/crm/nocodb", data=json.dumps(body), content_type="application/json")


def test_einrichten_ohne_token_im_crm(admin, verbindung):
    assert put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"}).status_code == 200
    data = admin.post("/api/crm/nocodb/discover").json()
    assert [t["title"] for t in data["tables"]] == ["Organisationen", "Sales"]
    assert all(t["enabled"] and t["new"] for t in data["tables"])

    data = put(admin, {"people_table": "mPeople", "tables": {"mSales": {"label": "Verkäufe", "in_sidebar": False}}}).json()
    sales = next(t for t in data["tables"] if t["id"] == "mSales")
    assert (sales["label"], sales["in_sidebar"]) == ("Verkäufe", False)
    assert "tok" not in json.dumps(data)
    assert "tok" not in (nocodb_config._path(nocodb_config.CONFIG_FILE)).read_text()

    cfg = nocodb.config()
    assert (cfg["url"], cfg["token"], cfg["table"], cfg["base"]) == ("https://data.example.org", "tok", "mPeople", "pBase")


def test_verschwundene_tabelle_wird_markiert(admin, verbindung, monkeypatch):
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    admin.post("/api/crm/nocodb/discover")
    monkeypatch.setattr(nocodb, "discover", lambda cfg: [dict(FOUND[0])])
    data = admin.post("/api/crm/nocodb/discover").json()
    sales = next(t for t in data["tables"] if t["id"] == "mSales")
    assert sales["gone"] is True
    assert not next(t for t in data["tables"] if t["id"] == "mPeople").get("new")


def test_andere_base_vergisst_die_tabellen(admin, verbindung):
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    admin.post("/api/crm/nocodb/discover")
    put(admin, {"people_table": "mPeople"})
    data = put(admin, {"base_id": "pAndere"}).json()
    assert (data["tables"], data["people_table"]) == ([], "")


def test_personentabelle_muss_es_geben(admin, verbindung):
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    assert put(admin, {"people_table": "mErfunden"}).status_code == 400


def test_abgleich_startet_einmal(admin, verbindung, monkeypatch):
    gestartet = []
    monkeypatch.setattr(api, "launch", lambda username: gestartet.append(username))
    monkeypatch.setattr(api, "alive", lambda pid: True)
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    admin.post("/api/crm/nocodb/discover")
    put(admin, {"people_table": "mPeople"})

    assert admin.post("/api/crm/nocodb/sync").json()["state"] == "running"
    assert admin.post("/api/crm/nocodb/sync").status_code == 409
    assert gestartet == ["chef"]


def test_unterbrochener_abgleich_gilt_als_gescheitert(admin):
    nocodb_config.write_sync({"state": "running", "pid": 999999999})
    assert admin.get("/api/crm/nocodb/sync").json()["state"] == "failed"


def test_ohne_personentabelle_kein_abgleich(admin, verbindung):
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    assert admin.post("/api/crm/nocodb/sync").status_code == 400


def test_nur_admins_richten_ein(client, db, verbindung):
    get_user_model().objects.create_user("mitarbeiter", password="geheim123")
    assert client.login(username="mitarbeiter", password="geheim123")
    # Lesen auch nicht: welche Base, welche Zuordnung ist Sache der Administratoren (Rechte, 20.10.2026).
    assert client.get("/api/crm/nocodb").status_code == 403
    assert client.get("/api/crm/nocodb/sync").status_code == 403
    assert put(client, {"connection_id": str(verbindung.id)}).status_code == 403
    assert client.post("/api/crm/nocodb/sync").status_code == 403


def test_verbindung_zeigt_ihre_nutzung(admin, verbindung):
    put(admin, {"connection_id": str(verbindung.id)})
    row = admin.get("/api/connections").json()["connections"][0]
    assert row["in_use"] == ["crm.connection.usedBy"]


def test_zuordnung_wird_geprueft_und_gilt(admin, verbindung, monkeypatch):
    found = [{"id": "mPeople", "title": "Kontakte", "rows": 1, "columns": [
        {"title": "Vorname", "type": "SingleLineText"}, {"title": "Nachname", "type": "SingleLineText"},
        {"title": "Firma", "type": "SingleLineText"},
        {"title": "Phase", "type": "SingleSelect", "options": ["Neu", "Gewonnen"]},
    ]}]
    monkeypatch.setattr(nocodb, "discover", lambda cfg: found)
    put(admin, {"connection_id": str(verbindung.id), "base_id": "pBase"})
    admin.post("/api/crm/nocodb/discover")
    put(admin, {"people_table": "mPeople"})

    falsch = put(admin, {"mapping": {"fields": {"contact.first_name": "Gibtsnicht"}, "status": {"Neu": "erfunden"}}})
    assert falsch.status_code == 400

    mapping = {
        "fields": {"contact.first_name": "Vorname", "contact.last_name": "Nachname", "contact.full_name": "",
                   "organization.name": "Firma", "lead.status": "Phase"},
        "status": {"Gewonnen": "kunde"},
    }
    data = put(admin, {"mapping": mapping}).json()
    assert data["mapping"]["fields"]["contact.first_name"] == "Vorname"
    assert data["mapping"]["fields"]["contact.role"] == "Position"  # Vorgabe bleibt

    from modules.crm.public import Contact

    row = {"Id": 1, "Vorname": "Anna", "Nachname": "von Beispiel", "Firma": "Beispiel AG", "Phase": "Gewonnen"}
    report = nocodb.import_rows([row, {**row, "Id": 2, "Vorname": "Ben", "Phase": "Neu"}], mapping=data["mapping"])
    anna = Contact.objects.get(external_id="1")
    assert (anna.first_name, anna.last_name, anna.organization.name, anna.organization.status) == (
        "Anna", "von Beispiel", "Beispiel AG", "kunde")
    assert report.status_unmapped == {"Neu": 1}
