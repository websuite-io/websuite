"""KI-Vorschläge im CRM: der Kontext einer Organisation für eine E-Mail, wer ihn bekommt, aus heisst aus."""

import json

import httpx
import pytest
from django.apps import apps
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry.access import write_access
from core.backend.registry.rights import write_rights
from core.backend.registry.state import ModuleState, write_state

PASSWORD = "geheim-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def dienst(monkeypatch, db):
    cache.clear()
    requests: list[dict] = []

    def handler(request: httpx.Request):
        requests.append(json.loads(request.content))
        body = b'data: {"choices":[{"delta":{"content":"Guten Tag"}}]}\n\ndata: [DONE]\n\n'
        return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret="sk", options={"model": "m"})
    return requests


@pytest.fixture
def firma(db):
    ben = get_user_model().objects.create_user("ben")
    Organization = apps.get_model("crm", "Organization")
    Contact = apps.get_model("crm", "Contact")
    Activity = apps.get_model("crm", "Activity")
    org = Organization.objects.create(user=ben, name="Acme", status="kunde", industry="Druck", city="Berlin",
                                      email="info@acme.example", street="Hauptstr. 1")
    anna = Contact.objects.create(user=ben, organization=org, first_name="Anna", last_name="Kundin", role="Einkauf",
                                  email="anna@acme.example", phone_number="1234567")
    Contact.objects.create(user=ben, organization=org, first_name="Carl", last_name="Technik", role="IT")
    org.contact = anna
    org.save()
    Activity.objects.create(user=ben, organization=org, kind="call", summary="Angebot besprochen", notes="Will 20 Lizenzen.")
    Activity.objects.create(user=ben, organization=org, kind="note", summary="Notiz", notes="Budget im Mai.")
    return org


def konto(username) -> Client:
    get_user_model().objects.create_user(username, password=PASSWORD)
    write_rights(django_settings.DATA_DIR, {"users": {username: ["ki.chat"]}})
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def kontext(client, org, field="email"):
    return client.post("/api/ki/suggest/context", content_type="application/json",
                       data=json.dumps({"kind": "crm.organization", "id": str(org.id), "field": field}))


def test_kontext_der_organisation_ohne_kontaktdaten(dienst, firma):
    anna = konto("anna")
    response = kontext(anna, firma)
    assert response.status_code == 200
    text = response.json()["text"]
    assert "Organisation: Acme" in text and "Status: Kunde" in text and "Branche: Druck" in text
    assert "Ansprechpartner: Anna Kundin (Einkauf)" in text and "Carl Technik (IT)" in text
    assert "Angebot besprochen" in text and "Will 20 Lizenzen." in text and "Budget im Mai." in text
    # Was kein Text braucht, geht nicht hinaus.
    for secret in ("anna@acme.example", "info@acme.example", "1234567", "Hauptstr."):
        assert secret not in text
    assert response.json()["options"] == []
    assert not dienst


def test_vorschlag_fuer_die_mail(dienst, firma):
    anna = konto("anna")
    response = anna.post("/api/ki/suggest", content_type="application/json",
                         data=json.dumps({"kind": "crm.organization", "id": str(firma.id), "field": "email"}))
    assert response.status_code == 200
    assert b"Guten Tag" in b"".join(response.streaming_content)
    assert "Acme" in dienst[0]["messages"][1]["content"]


def test_nur_das_feld_email_und_nur_mit_zugang_zum_crm(dienst, firma):
    anna = konto("anna")
    assert kontext(anna, firma, field="note").status_code == 404
    write_access(django_settings.DATA_DIR, {"crm": ("vertrieb",)})
    assert kontext(anna, firma).status_code == 404


def test_aus_heisst_aus(dienst, firma, settings):
    anna = konto("anna")
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.ki"})))
    assert kontext(anna, firma).status_code == 404
    assert "crm.ki" not in anna.get("/api/modules/enabled").json()["enabled"]
    # Ist die KI aus, ruht auch die Erweiterung (sie haengt von ihr ab).
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"ki"})))
    assert "crm.ki" not in anna.get("/api/modules/enabled").json()["enabled"]
    assert not dienst


def test_getrennte_kartei_nur_organisationen_des_eigenen_unternehmens(dienst, db):
    """Getrennte Kundenkartei (CRM 0.8): eine Organisation eines fremden Unternehmens gibt es auch fuer die KI nicht."""
    from core.backend.database import companies
    from core.backend.database.actor import acting_as
    from core.backend.platform.models import Company, CompanyMember

    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    admin = get_user_model().objects.create_user("kartei", password=PASSWORD, is_staff=True)
    admin_client = Client()
    assert admin_client.login(username="kartei", password=PASSWORD)
    assert admin_client.put("/api/crm/settings", data=json.dumps({"customer_file": "separate"}),
                            content_type="application/json").status_code == 200
    anna = konto("anna")
    cora = get_user_model().objects.create_user("cora")
    CompanyMember.objects.create(user=get_user_model().objects.get(username="anna"), company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    Organization = apps.get_model("crm", "Organization")
    with acting_as(admin):
        eigen = Organization.objects.create(user=admin, name="Acme", company=erste)
        fremd = Organization.objects.create(user=admin, name="Moto GmbH", company=zweite)
    assert kontext(anna, eigen).status_code == 200
    response = kontext(anna, fremd)
    assert response.status_code == 404 and "Moto" not in response.content.decode()
    assert kontext(anna, type("X", (), {"id": "kaputt"})()).status_code == 404
