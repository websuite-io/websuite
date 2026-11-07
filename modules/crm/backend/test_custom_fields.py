"""
Zusatzfelder des Core an Organisationen und Kontakten (CRM, Core 1.3.4): angemeldet, in `/api/db`
lesbar und schreibbar, Werte gehen mit der Zeile - auch ueber die Kaskade Organisation → Kontakt.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import CustomField, CustomFieldValue

from .models import Contact, Organization


@pytest.fixture
def admin(client, db):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def test_organisationen_und_kontakte_sind_anpassbar(client, admin):
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["crm_organizations"]["label_columns"] == ["name"]
    assert "crm_contacts" in tables
    assert "crm_leads" not in tables


def test_werte_an_organisation_und_kontakt(client, admin):
    assert post(client, "/api/custom-fields", {"table": "crm_organizations", "name": "x_kundennr", "kind": "text",
                                               "label_de": "Kundennummer", "required": True}).status_code == 200
    assert post(client, "/api/custom-fields", {"table": "crm_contacts", "name": "x_firma", "kind": "reference",
                                               "label_de": "Firma", "options": {"target": "crm_organizations"}
                                               }).status_code == 200
    assert post(client, "/api/db/crm_organizations", {"name": "Ohne"}).status_code == 400
    org = post(client, "/api/db/crm_organizations", {"name": "Muster GmbH", "x_kundennr": "K-1"}).json()[0]
    assert org["x_kundennr"] == "K-1"
    contact = post(client, "/api/db/crm_contacts", {"organization_id": org["id"], "last_name": "Muster",
                                                    "x_firma": org["id"]}).json()[0]
    assert contact["x_firma"] == org["id"]
    assert [o["name"] for o in client.get("/api/db/crm_organizations?x_kundennr=eq.K-1").json()] == ["Muster GmbH"]

    # Die Organisation geht in den Papierkorb, ihre Kontakte mit - die Werte bleiben fuer das
    # Wiederherstellen (Core 1.3.8). Endgueltig geloescht gehen alle Werte (Kaskade).
    Organization.objects.filter(pk=org["id"]).delete()
    assert not Contact.objects.exists() and Contact.all_objects.exists()
    assert CustomFieldValue.objects.count() == 2
    Organization.all_objects.filter(pk=org["id"]).hard_delete()
    assert not Contact.all_objects.exists()
    assert not CustomFieldValue.objects.exists()
    assert CustomField.objects.count() == 2


def test_abgeschaltetes_crm_zeigt_keine_felder(client, admin, monkeypatch):
    from core.backend.registry import state

    monkeypatch.setattr(state, "is_enabled", lambda module: module != "crm")
    names = [t["name"] for t in client.get("/api/custom-fields").json()["tables"]]
    assert "crm_organizations" not in names
    assert client.get("/api/custom-fields?table=crm_organizations").status_code == 404


# --- Verweis als Link, Pflicht auf den eigenen Wegen des CRM ------------------------------------


def test_seiten_der_zeilen_fuer_verweise(client, admin):
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["crm_organizations"]["row_href"] == "/crm/organisation/{id}"
    assert tables["crm_contacts"]["row_href"] == "/crm/kontakt/{id}"


@pytest.fixture
def pflicht(client, admin):
    """Pflichtfelder an Organisation und Kontakt."""
    for table, name in (("crm_organizations", "x_kundennr"), ("crm_contacts", "x_rolle")):
        assert post(client, "/api/custom-fields", {"table": table, "name": name, "kind": "text",
                                                   "label_de": name, "required": True}).status_code == 200
    return admin


def tool(name):
    from core.backend.registry import MCP_TOOLS

    return MCP_TOOLS[name].handler


def test_mcp_prueft_pflicht_vor_dem_anlegen(pflicht):
    from core.backend.registry import McpToolError

    with pytest.raises(McpToolError, match="x_kundennr"):
        tool("crm_create_organization")(pflicht, {"name": "Ohne"})
    with pytest.raises(McpToolError, match="Unbekanntes Zusatzfeld"):
        tool("crm_create_organization")(pflicht, {"name": "Tipp", "custom": {"x_kundennr": "1", "x_tipp": "a"}})
    assert not Organization.objects.exists()

    org = tool("crm_create_organization")(pflicht, {"name": "Mit", "custom": {"x_kundennr": "K-7"}})
    assert org["custom"] == {"x_kundennr": "K-7"}
    with pytest.raises(McpToolError, match="x_rolle"):
        tool("crm_create_contact")(pflicht, {"organization_id": org["id"], "last_name": "Ohne"})
    assert not Contact.objects.exists()
    contact = tool("crm_create_contact")(pflicht, {"organization_id": org["id"], "last_name": "Muster",
                                                   "custom": {"x_rolle": "Chefin"}})
    assert contact["custom"] == {"x_rolle": "Chefin"}

    # Aendern: Pflicht nur fuer das, was geleert werden soll.
    assert tool("crm_update_organization")(pflicht, {"organization_id": org["id"], "source": "Messe"})["custom"] \
        == {"x_kundennr": "K-7"}
    with pytest.raises(McpToolError, match="Pflichtfeld"):
        tool("crm_update_organization")(pflicht, {"organization_id": org["id"], "custom": {"x_kundennr": None}})
    changed = tool("crm_update_organization")(pflicht, {"organization_id": org["id"], "custom": {"x_kundennr": "K-8"}})
    assert changed["custom"] == {"x_kundennr": "K-8"}
    assert tool("crm_get_organization")(pflicht, {"organization_id": org["id"]})["custom"] == {"x_kundennr": "K-8"}


def test_person_mit_firma_prueft_pflicht(client, pflicht):
    def person(**body):
        return post(client, "/api/crm/people", {"first_name": "Eva", "last_name": "Muster", "company": "Neu GmbH",
                                               **body})

    assert person().status_code == 400
    assert person(custom={"x_rolle": "Chefin"}).status_code == 400  # die Firma ist neu - ihr Pflichtfeld fehlt
    assert not Organization.objects.exists() and not Contact.objects.exists()
    created = person(custom={"x_rolle": "Chefin"}, organization_custom={"x_kundennr": "K-1"})
    assert created.status_code == 200, created.content
    org = client.get(f"/api/db/crm_organizations?id=eq.{created.json()['organization_id']}").json()[0]
    contact = client.get(f"/api/db/crm_contacts?id=eq.{created.json()['contact_id']}").json()[0]
    assert (org["x_kundennr"], contact["x_rolle"]) == ("K-1", "Chefin")
    # Eine gefundene Firma bleibt, wie sie ist - nur der Kontakt braucht seine Felder.
    again = post(client, "/api/crm/people", {"first_name": "Max", "company": "neu gmbh", "custom": {"x_rolle": "IT"}})
    assert again.status_code == 200, again.content
    assert again.json()["organization_id"] == created.json()["organization_id"]


def test_formular_der_webseite_kennt_die_pflicht_nicht(pflicht):
    """Ein Weg von aussen: die Anfrage aus dem Formular legt Firma und Kontakt trotzdem an."""
    from modules.crm.public import organization_from_form

    result = organization_from_form(user=pflicht, first_name="Eva", last_name="Neu", company="Von Aussen",
                                    email="eva@aussen.de")
    org = Organization.objects.get(pk=result["organization_id"])
    assert org.name == "Von Aussen" and not CustomFieldValue.objects.exists()


def test_eigene_tabelle_verweist_auf_organisationen(client, admin):
    """Eine eigene Tabelle des Core (Core 1.3.4, Stufe 4) zeigt auf das CRM - und das CRM auf sie."""
    from core.backend.database import custom_tables

    try:
        response = post(client, "/api/custom-tables", {"name": "t_fahrzeuge", "label_de": "Fahrzeug",
                                                       "plural_de": "Fahrzeuge", "prefix": "FZ"})
        assert response.status_code == 200, response.content
        assert post(client, "/api/custom-fields", {"table": "t_fahrzeuge", "name": "x_halter", "kind": "reference",
                                                   "label_de": "Halter", "options": {"target": "crm_organizations"}
                                                   }).status_code == 200
        assert post(client, "/api/custom-fields", {"table": "crm_organizations", "name": "x_dienstwagen",
                                                   "kind": "reference", "label_de": "Dienstwagen",
                                                   "options": {"target": "t_fahrzeuge"}}).status_code == 200
        org = post(client, "/api/db/crm_organizations", {"name": "Muster GmbH"}).json()[0]
        auto = post(client, "/api/db/t_fahrzeuge", {"x_halter": org["id"]}).json()[0]
        assert (auto["display_id"], auto["x_halter"]) == ("FZ1", org["id"])
        response = client.patch(f"/api/db/crm_organizations?id=eq.{org['id']}",
                                data=json.dumps({"x_dienstwagen": auto["id"]}), content_type="application/json")
        assert response.status_code == 200 and response.json()[0]["x_dienstwagen"] == auto["id"]
        assert [a["display_id"] for a in client.get(f"/api/db/t_fahrzeuge?x_halter=eq.{org['id']}").json()] == ["FZ1"]
        # Geht die Organisation, geht ihr Wert am Fahrzeug nicht von selbst - der Verweis zeigt dann ins Leere,
        # wie bei jedem Verweis-Zusatzfeld; der Datensatz bleibt.
        Organization.objects.filter(pk=org["id"]).delete()
        assert client.get("/api/db/t_fahrzeuge").json()[0]["display_id"] == "FZ1"
    finally:
        custom_tables.forget()
