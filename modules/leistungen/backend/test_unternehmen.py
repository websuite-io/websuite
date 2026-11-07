"""
Leistungen je Unternehmen (Leistungen 0.2, Core 1.3.5 Stufe 3): fremde gibt es nicht, angelegt wird im
gewaehlten Unternehmen, getrennte Kartei nur an eigenen Organisationen, der Katalog ist gemeinsam,
Sicherung im Rundlauf.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import Company, CompanyMember

from .models import Product, Service

PASSWORD = "Richtig-2026-x"
Organization = apps.get_model("crm", "Organization")


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def kartei(mode: str) -> None:
    """Die Kundenkartei des CRM umstellen - ueber seinen Endpunkt (nur `crm/public` ist importierbar)."""
    from django.test import Client

    admin = get_user_model().objects.filter(username="kartei-admin").first() or \
        get_user_model().objects.create_user("kartei-admin", password=PASSWORD, is_staff=True)
    client = Client()
    assert client.login(username=admin.username, password=PASSWORD)
    response = client.put("/api/crm/settings", data=json.dumps({"customer_file": mode}), content_type="application/json")
    assert response.status_code == 200, response.content


@pytest.fixture
def welt(db):
    kartei("shared")
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "cora"))
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        produkt = Product.objects.create(user=anna, name="Webseite")
        Service.objects.create(user=anna, organization=acme, title="Hosting", product=produkt)
    yield {"erste": erste, "zweite": zweite, "anna": anna, "cora": cora, "acme": acme, "produkt": produkt}
    kartei("shared")


def test_leistungen_je_unternehmen_katalog_gemeinsam(client, welt):
    login(client, welt["cora"])
    assert client.get("/api/db/leistungen_services").json() == []
    assert [p["name"] for p in client.get("/api/db/leistungen_products").json()] == ["Webseite"]
    row = send(client, "post", "/api/db/leistungen_services",
               {"organization_id": str(welt["acme"].pk), "title": "Wartung", "product_id": str(welt["produkt"].pk)}).json()[0]
    assert row["company_id"] == str(welt["zweite"].pk)  # gemeinsame Kartei: jede Organisation
    kartei("separate")
    assert send(client, "post", "/api/db/leistungen_services",
                {"organization_id": str(welt["acme"].pk), "title": "Nein"}).status_code == 400
    login(client, welt["anna"])
    assert [s["title"] for s in client.get("/api/db/leistungen_services").json()] == ["Hosting"]


def test_sicherung_rundlauf(welt):
    data = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(welt["anna"])}
    assert [r["company_id"] for r in data["leistungen_services"]] == [str(welt["erste"].pk)]
    assert not [r for name, t, q in export_tables(welt["cora"]) if name == "leistungen_services" for r in q]
    Service.objects.all().delete()
    restore_atomically(welt["anna"], data, lambda path: None)
    assert Service.objects.get().company_id == welt["erste"].pk
