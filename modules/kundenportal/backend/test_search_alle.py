"""
Suche über alle Module (Kunden-Portal 1.0): Portal-Zugänge nur für Administratoren, nur aus der Sitzung, nur in
den Unternehmen, die das Konto sieht, und nur an Organisationen, die es im CRM sieht.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.database.companies import first_company
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, Company
from core.backend.platform.portal import create_portal_user

PASSWORD = "ein-langes-Passwort-17"


def kartei(mode: str) -> None:
    client = Client()
    assert client.login(username="chefin", password=PASSWORD)
    response = client.put("/api/crm/settings", data=json.dumps({"customer_file": mode}), content_type="application/json")
    assert response.status_code == 200, response.content


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    User = get_user_model()
    User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    User.objects.create_user("ben", password=PASSWORD)
    a = first_company()
    b = Company.objects.create(name="OpenMoto", short="OM", position=1, groups=["*"])
    Organization = apps.get_model("crm", "Organization")
    acme = Organization.objects.create(name="Acme", company=a)
    kartei("shared")
    create_portal_user(username="ina", email="ina.meier@acme.example", password=PASSWORD, module="kundenportal",
                       subject=str(acme.pk), first_name="Ina", last_name="Meier", company=a)
    create_portal_user(username="olaf", email="olaf.meier@acme.example", password=PASSWORD, module="kundenportal",
                       subject=str(acme.pk), first_name="Olaf", last_name="Meier", company=b)
    yield {"a": a, "b": b, "acme": acme}
    kartei("shared")


def treffer(username, q="meier", **headers):
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    response = client.get("/api/search", {"q": q}, **headers)
    assert response.status_code == 200, response.content
    return [(h["title"], h["href"], h["detail"])
            for g in response.json()["groups"] if g["module"] == "kundenportal" for h in g["hits"]]


def test_administrator_findet_zugaenge_nach_name_und_mail(welt):
    href = f"/crm/organisation/{welt['acme'].pk}"
    assert treffer("chefin") == [("Ina Meier", href, "ina.meier@acme.example · Acme"),
                                 ("Olaf Meier", href, "olaf.meier@acme.example · Acme")]
    assert [t[0] for t in treffer("chefin", "olaf.meier@")] == ["Olaf Meier"]
    assert [t[0] for t in treffer("chefin", "Ina Meier")] == ["Ina Meier"]


def test_ohne_administrator_nichts(welt):
    assert treffer("ben") == []


def test_nur_zugaenge_des_gewaehlten_unternehmens(welt):
    assert [t[0] for t in treffer("chefin", HTTP_X_COMPANY=str(welt["b"].pk))] == ["Olaf Meier"]


def test_nur_an_organisationen_die_das_crm_zeigt(welt):
    """Getrennte Kartei: Acme gehört dem ersten Unternehmen - unter OpenMoto gibt es sie nicht, auch ihre Zugänge nicht."""
    kartei("separate")
    assert treffer("chefin", HTTP_X_COMPANY=str(welt["b"].pk)) == []


def test_mit_api_schluessel_nichts(welt, monkeypatch):
    monkeypatch.setattr("core.backend.platform.exports.can_export", lambda user: True)
    secret = new_secret()
    ApiKey.objects.create(user=get_user_model().objects.get(username="chefin"), name="k", key_hash=digest(secret),
                          prefix=secret[:8], scope=ApiKey.READ)
    response = Client().get("/api/search", {"q": "meier"}, HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    assert [g for g in response.json()["groups"] if g["module"] == "kundenportal"] == []
