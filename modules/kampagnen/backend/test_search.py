"""
Suche über alle Module (Kampagnen 1.0): Kampagnen nur mit `kampagnen.analytics`, Formulare nur für Administratoren,
beides nur aus den Unternehmen, die das Konto sieht.
"""

import pytest
from django.apps import apps
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.database import companies
from core.backend.platform.models import Company, CompanyMember
from core.backend.registry.rights import write_rights

from .models import Attribution, FormHook

PASSWORD = "Richtig-2026-x"
Organization = apps.get_model("crm", "Organization")


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def welt(db):
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    anna = User.objects.create_user("anna", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    write_rights(django_settings.DATA_DIR, {"users": {"anna": ["kampagnen.analytics"], "cora": ["kampagnen.analytics"]}})
    form = FormHook.objects.create(name="Herbst-Landingpage", company=erste)
    fremd = FormHook.objects.create(name="Herbst geheim", company=zweite)
    acme = Organization.objects.create(name="Acme", company=erste)
    om = Organization.objects.create(name="OM Kunde", company=zweite)
    for _ in range(2):
        Attribution.objects.create(organization=acme, form=form, form_name=form.name, utm_campaign="herbst & mehr",
                                   company=erste)
    Attribution.objects.create(organization=om, form=fremd, form_name=fremd.name, utm_campaign="herbst-geheim",
                               company=zweite)
    return {"form": form, "fremd": fremd}


def treffer(username, q="herbst"):
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    response = client.get("/api/search", {"q": q})
    assert response.status_code == 200, response.content
    return [(h["kind"], h["title"], h["href"], h["detail"])
            for g in response.json()["groups"] if g["module"] == "kampagnen" for h in g["hits"]]


def test_kampagne_mit_zahl_und_gefilterten_einsendungen(welt):
    assert treffer("anna") == [("kampagnen.search.campaign", "herbst & mehr",
                                "/kampagnen/einsendungen?kampagne=herbst%20%26%20mehr", "2 Einsendungen")]


def test_fremdes_unternehmen_bleibt_fremd(welt):
    assert treffer("cora") == [("kampagnen.search.campaign", "herbst-geheim",
                                "/kampagnen/einsendungen?kampagne=herbst-geheim", "1 Einsendung")]


def test_ohne_recht_keine_kampagnen(welt):
    write_rights(django_settings.DATA_DIR, {"users": {"cora": ["kampagnen.analytics"]}})
    assert treffer("anna") == []


def test_formulare_nur_fuer_administratoren(welt):
    hits = treffer("chefin")
    assert {h[1] for h in hits if h[0] == "kampagnen.search.campaign"} == {"herbst & mehr", "herbst-geheim"}
    assert [h[1:3] for h in hits if h[0] == "kampagnen.search.form"] == [
        ("Herbst geheim", f"/kampagnen/formulare?formular={welt['fremd'].pk}"),
        ("Herbst-Landingpage", f"/kampagnen/formulare?formular={welt['form'].pk}")]
    # Im gewählten Unternehmen nur dessen Formulare.
    client = Client()
    assert client.login(username="chefin", password=PASSWORD)
    zweite = Company.objects.get(short="OM")
    body = client.get("/api/search", {"q": "herbst"}, HTTP_X_COMPANY=str(zweite.pk)).json()
    titles = [h["title"] for g in body["groups"] if g["module"] == "kampagnen" for h in g["hits"]]
    assert titles == ["herbst-geheim", "Herbst geheim"]
