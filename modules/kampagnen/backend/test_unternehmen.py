"""
Kampagnen je Unternehmen (Kampagnen 0.5, Core 1.3.5 Stufe 3): ein Formular gehoert einem Unternehmen,
Organisation, Person und Herkunft seiner Einsendungen landen dort; Formulare und Herkunft fremder Unternehmen gibt es nicht.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database import companies
from core.backend.platform.models import Company, CompanyMember

from .models import Attribution, FormHook

PASSWORD = "Richtig-2026-x"
Contact, Organization = (apps.get_model("crm", name) for name in ("Contact", "Organization"))


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


@pytest.fixture
def welt(db):
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    anna = get_user_model().objects.create_user("anna", password=PASSWORD)
    erste.groups = []
    erste.save()
    CompanyMember.objects.create(user=anna, company=erste)
    return {"erste": erste, "zweite": zweite, "chefin": chefin, "anna": anna}


def test_einsendung_landet_im_unternehmen_des_formulars(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    form = send(client, "post", "/api/kampagnen/forms", {"name": "OM", "company_id": str(welt["zweite"].pk)}).json()
    assert form["company_id"] == str(welt["zweite"].pk)
    token = FormHook.objects.get(pk=form["id"]).token
    payload = {"data": {"a": {"name": "E-Mail", "value": "ina@x.de"}, "b": {"name": "Firma", "value": "X AG"}}}
    assert client.post(f"/api/kampagnen/hook/{token}", data=json.dumps(payload),
                       content_type="application/json").status_code == 200
    herkunft = Attribution.objects.get()
    assert herkunft.company_id == welt["zweite"].pk
    assert Organization.objects.get(pk=herkunft.organization_id).company_id == welt["zweite"].pk
    assert Contact.objects.get(pk=herkunft.contact_id).company_id == welt["zweite"].pk
    # Formulare und Herkunft nur im gewaehlten Unternehmen.
    erste = {"HTTP_X_COMPANY": str(welt["erste"].pk)}
    assert client.get("/api/kampagnen/forms", **erste).json()["forms"] == []
    assert send(client, "patch", f"/api/kampagnen/forms/{form['id']}", {"name": "x"}, **erste).status_code == 404
    assert client.get("/api/db/kampagnen_attributions", **erste).json() == []
    assert len(client.get("/api/db/kampagnen_attributions").json()) == 1
    overview = client.get("/api/kampagnen/overview", **erste).json()
    assert overview["totals"]["leads"] == 0
    assert client.get("/api/kampagnen/overview").json()["totals"]["leads"] == 1


def test_schluessel_eines_fremden_formulars_bleibt(client, welt):
    """Im gewaehlten Unternehmen gibt es das Formular eines anderen nicht - auch nicht zum Erneuern."""
    assert client.login(username="chefin", password=PASSWORD)
    form_id = send(client, "post", "/api/kampagnen/forms", {"name": "OM", "company_id": str(welt["zweite"].pk)}).json()["id"]
    token = FormHook.objects.get(pk=form_id).token
    erste = {"HTTP_X_COMPANY": str(welt["erste"].pk)}
    assert send(client, "post", f"/api/kampagnen/forms/{form_id}/token", **erste).status_code == 404
    assert FormHook.objects.get(pk=form_id).token == token
    zweite = {"HTTP_X_COMPANY": str(welt["zweite"].pk)}
    assert send(client, "post", f"/api/kampagnen/forms/{form_id}/token", **zweite).status_code == 200
    assert FormHook.objects.get(pk=form_id).token != token
