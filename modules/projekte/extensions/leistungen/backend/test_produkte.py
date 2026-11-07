"""Produkte an Projekten (Nummern Stufe 2): das Produkt steht in der Nummer, sie bleibt, aus heisst aus."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.errors import DataRuleError
from core.backend.registry import MCP_TOOLS

Project = apps.get_model("projekte", "Project")
Product = apps.get_model("leistungen", "Product")
Service = apps.get_model("leistungen", "Service")


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def firma(anna):
    return apps.get_model("crm", "Organization").objects.create(user=anna, name="Acme")


def aus(settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.leistungen"})))


def test_mit_und_ohne_produkt(anna, firma):
    webseite = Product.objects.create(name="Webseite")  # P1
    mit = Project.objects.create(user=anna, name="Relaunch", organization=firma, product_id=webseite.id)
    ohne = Project.objects.create(user=anna, name="Beratung", organization=firma)
    nur_produkt = Project.objects.create(user=anna, name="Intern", product_id=webseite.id)
    assert mit.display_id == f"{firma.display_id}P1PR1"
    assert ohne.display_id == f"{firma.display_id}PR2"
    assert nur_produkt.display_id == "P1PR3"


def test_die_nummer_bleibt_wenn_das_produkt_wechselt(anna, firma):
    webseite, wartung = Product.objects.create(name="Webseite"), Product.objects.create(name="Wartung")
    p = Project.objects.create(user=anna, name="Relaunch", organization=firma, product_id=webseite.id)
    p.product_id = wartung.id
    p.save()
    p.refresh_from_db()
    assert (p.display_id, str(p.product_id)) == (f"{firma.display_id}P1PR1", str(wartung.id))


def test_ueber_die_api_und_mcp(client, anna, firma):
    webseite = Product.objects.create(name="Webseite")
    assert client.login(username="anna", password="geheim123")
    row = client.post("/api/db/projekte_projects", content_type="application/json", data=json.dumps(
        {"name": "Relaunch", "organization_id": str(firma.id), "product_id": str(webseite.id)})).json()[0]
    assert row["display_id"] == f"{firma.display_id}P1PR1" and row["product_id"] == str(webseite.id)
    falsch = client.post("/api/db/projekte_projects", content_type="application/json", data=json.dumps(
        {"name": "X", "product_id": "00000000-0000-0000-0000-000000000009"}))
    assert falsch.status_code == 400 and "Produkt" in falsch.json()["detail"]
    neu = MCP_TOOLS["projekte_create"].handler(anna, {"name": "Shop", "organization_id": str(firma.id),
                                                      "product_id": str(webseite.id)})
    assert neu["number"] == f"{firma.display_id}P1PR2"


def test_aus_heisst_aus(anna, firma, settings):
    webseite = Product.objects.create(name="Webseite")
    aus(settings)
    with pytest.raises(DataRuleError):
        Project.objects.create(user=anna, name="Relaunch", organization=firma, product_id=webseite.id)
    assert Project.objects.create(user=anna, name="Ohne", organization=firma).display_id == f"{firma.display_id}PR1"


def test_umstellen_nimmt_das_produkt_aus_den_leistungen(anna, firma):
    from modules.projekte.public import renumber_projects as renumber

    webseite, wartung = Product.objects.create(name="Webseite"), Product.objects.create(name="Wartung")
    eindeutig = Project.objects.create(user=anna, name="Relaunch", organization=firma)
    gemischt = Project.objects.create(user=anna, name="Alles", organization=firma)
    for title, product, project in (("Seite", webseite, eindeutig), ("Pflege", webseite, eindeutig),
                                    ("Seite", webseite, gemischt), ("Pflege", wartung, gemischt)):
        Service.objects.create(organization=firma, title=title, product=product, project_id=project.id)
    result = renumber()
    eindeutig.refresh_from_db(), gemischt.refresh_from_db()
    assert (eindeutig.display_id, eindeutig.product_id) == (f"{firma.display_id}P1PR1", webseite.id)
    assert (gemischt.display_id, gemischt.product_id) == (f"{firma.display_id}PR2", None)
    assert [name for _, name, _ in result["plan"].products] == ["Relaunch"]
