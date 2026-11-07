"""
Zusatzfelder des Core an Leistungen und Produkten (Core 1.3.4): angemeldet, mit Adresse fuer
Verweise (die Seite einer Leistung `/leistungen/leistung/<id>`, ein Produkt mit `?produkt=`), in
`/api/db` als `x_…` mit Filter und Pflicht, und als Rueckverweis auf einer Organisation.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model


@pytest.fixture
def admin(client, db):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def test_leistungen_und_produkte_sind_anpassbar(client, admin):
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["leistungen_services"]["row_href"] == "/leistungen/leistung/{id}"
    assert tables["leistungen_products"]["row_href"] == "/leistungen/produkte?produkt={id}"


def test_werte_filter_und_pflicht(client, admin):
    for table, spec in (("leistungen_services", {"name": "x_vertragsende", "kind": "date", "required": True}),
                        ("leistungen_products", {"name": "x_lizenz", "kind": "boolean"}),
                        ("leistungen_services", {"name": "x_produkt", "kind": "reference",
                                                 "options": {"target": "leistungen_products"}})):
        assert post(client, "/api/custom-fields", {"table": table, "label_de": spec["name"], **spec}).status_code == 200
    produkt = post(client, "/api/db/leistungen_products", {"name": "Server", "x_lizenz": True}).json()[0]
    assert produkt["x_lizenz"] is True
    assert [p["name"] for p in client.get("/api/db/leistungen_products?x_lizenz=eq.true").json()] == ["Server"]

    firma = apps.get_model("crm", "Organization").objects.create(user=admin, name="Acme")
    row = {"organization_id": str(firma.id), "title": "Wartung"}
    assert post(client, "/api/db/leistungen_services", row).status_code == 400
    service = post(client, "/api/db/leistungen_services", {**row, "x_vertragsende": "2027-12-31",
                                                           "x_produkt": produkt["id"]}).json()[0]
    assert (service["x_vertragsende"], service["x_produkt"]) == ("2027-12-31", produkt["id"])
    assert len(client.get("/api/db/leistungen_services?x_vertragsende=lte.2027-12-31").json()) == 1
    assert client.get("/api/db/leistungen_services?x_vertragsende=gt.2028-01-01").json() == []


def test_rueckverweis_von_leistungen(client, admin):
    """Ein Verweis-Feld an Leistungen auf Organisationen - die Organisation sieht, wer auf sie zeigt."""
    assert post(client, "/api/custom-fields", {"table": "leistungen_services", "name": "x_partner", "kind": "reference",
                                               "label_de": "Partner", "options": {"target": "crm_organizations"}}
                ).status_code == 200
    Organization = apps.get_model("crm", "Organization")
    kunde = Organization.objects.create(user=admin, name="Acme")
    partner = Organization.objects.create(user=admin, name="Partner GmbH")
    service = post(client, "/api/db/leistungen_services", {"organization_id": str(kunde.id), "title": "Wartung",
                                                           "x_partner": str(partner.id)}).json()[0]
    response = client.get(f"/api/custom-fields/backlinks?table=crm_organizations&id={partner.id}")
    assert response.status_code == 200, response.content
    [gruppe] = response.json()["groups"]
    assert (gruppe["table"], gruppe["row_href"], gruppe["total"]) == ("leistungen_services", "/leistungen/leistung/{id}", 1)
    # Benannt nach `label_columns` - Bezeichnung und Organisation.
    assert gruppe["rows"] == [{"id": service["id"], "label": "Wartung Acme", "display_id": ""}]
    assert client.get(f"/api/custom-fields/backlinks?table=crm_organizations&id={kunde.id}").json()["groups"] == []
