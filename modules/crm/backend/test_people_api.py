"""
`POST /api/crm/people` - eine Person anlegen (Organisation und Kontakt in einem Zug), und
`GET /api/crm/lead-aliases/{id}` - die Organisation zu einer alten Lead-Kennung. Seit CRM 0.9, vorher
`POST /api/crm/leads` und `GET /api/crm/leads/{id}/organization`.
"""

import json
import uuid

import pytest
from django.contrib.auth import get_user_model

from .models import Activity, Contact, LeadAlias, Organization


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def mitarbeiter(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def firma(db):
    org = Organization.objects.create(name="Beispiel GmbH", status="quali_call")
    contact = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster")
    Organization.objects.filter(pk=org.pk).update(contact=contact)
    org.refresh_from_db()
    return org


def test_person_in_gefundener_firma(mitarbeiter, firma):
    response = post(mitarbeiter, "/api/crm/people", {
        "first_name": "Clara", "last_name": "Weiß", "company": "beispiel gmbh", "role": "Einkauf",
        "phone": "+49 151 2345678", "status": "lead", "source": "Messe", "notes": "Kam am Stand vorbei",
    })
    assert response.status_code == 200, response.content
    data = response.json()
    assert set(data) == {"organization_id", "contact_id"}
    assert data["organization_id"] == str(firma.pk)  # gleiche Firma, anders geschrieben
    neu = Contact.objects.get(pk=data["contact_id"])
    assert (neu.first_name, neu.role, neu.phone_dial, neu.notes) == (
        "Clara", "Einkauf", "tel:+491512345678", "Kam am Stand vorbei")
    firma.refresh_from_db()
    # Gefunden: der Status geht nur weiter, nicht zurueck; was fehlt, kommt dazu; der Ansprechpartner bleibt.
    assert (firma.status, firma.source, firma.contact.first_name) == ("quali_call", "Messe", "Ben")


def test_person_bringt_einen_weiteren_status(mitarbeiter, firma):
    data = post(mitarbeiter, "/api/crm/people", {"first_name": "Dora", "company": "Beispiel GmbH",
                                                 "status": "kunde"}).json()
    firma.refresh_from_db()
    assert firma.status == "kunde"
    eintrag = Activity.objects.get(organization=firma, kind=Activity.STATUS_CHANGE)
    assert (eintrag.status_from, eintrag.status_to, eintrag.user.username) == ("quali_call", "kunde", "anna")
    assert data["organization_id"] == str(firma.pk)


def test_person_in_neuer_firma(mitarbeiter, db):
    anna = get_user_model().objects.get(username="anna")
    data = post(mitarbeiter, "/api/crm/people", {"first_name": "Eva", "last_name": "Neu", "company": "Neu AG",
                                                 "status": "mehrwert_call", "source": "Empfehlung",
                                                 "assigned_to_id": anna.pk}).json()
    org = Organization.objects.get(pk=data["organization_id"])
    assert (org.name, org.status, org.source, org.assigned_to_id, str(org.contact_id)) == (
        "Neu AG", "mehrwert_call", "Empfehlung", anna.pk, data["contact_id"])
    # Ohne Firma: der Name der Person.
    data = post(mitarbeiter, "/api/crm/people", {"first_name": "Fritz", "last_name": "Solo"}).json()
    org = Organization.objects.get(pk=data["organization_id"])
    assert (org.name, org.status) == ("Fritz Solo", "lead")


def test_falsche_eingaben(mitarbeiter, db):
    assert post(mitarbeiter, "/api/crm/people", {"company": "X"}).status_code == 400
    assert post(mitarbeiter, "/api/crm/people", {"last_name": "Y", "phone": "abc"}).status_code == 400
    assert post(mitarbeiter, "/api/crm/people", {"last_name": "Y", "status": "erfunden"}).status_code == 400
    assert not Organization.objects.exists()


def test_ohne_anmeldung(client, db):
    assert post(client, "/api/crm/people", {"last_name": "Y"}).status_code in (401, 403)
    assert client.get(f"/api/crm/lead-aliases/{uuid.uuid4()}").status_code in (401, 403)


def test_lead_alias(mitarbeiter, firma):
    alt = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=firma).lead_id
    assert mitarbeiter.get(f"/api/crm/lead-aliases/{alt}").json() == {"organization_id": str(firma.pk)}
    assert mitarbeiter.get(f"/api/crm/lead-aliases/{uuid.uuid4()}").status_code == 404
    assert mitarbeiter.get("/api/crm/lead-aliases/kaputt").status_code == 404
