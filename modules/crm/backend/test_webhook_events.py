"""Die Ereignisse des CRM gehen als Webhook hinaus - nur was Menschen tun, nie beim Import."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform import events
from core.backend.platform.models import WebhookDelivery

from .models import Activity, Contact, Organization
from .signals import importing

ALL = ["crm.organization.created", "crm.organization.status_changed", "crm.contact.created", "crm.lead.created",
       "crm.lead.status_changed", "crm.activity.created"]


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def abo(db):
    return events.subscribe("https://hooks.example.org/in", ALL, label="n8n")


def sent(name: str) -> list[dict]:
    return [d.payload["data"] for d in WebhookDelivery.objects.filter(event=name).order_by("created_at")]


def test_alle_ereignisse_sind_angemeldet():
    assert set(ALL) <= {event.name for event in events.available_events()}


def test_angelegt_und_statuswechsel(abo, django_capture_on_commit_callbacks):
    chef = get_user_model().objects.create_user("chef")
    with django_capture_on_commit_callbacks(execute=True):
        org = Organization.objects.create(name="Muster GmbH", city="Köln", assigned_to=chef)
        contact = Contact.objects.create(organization=org, first_name="Anna", last_name="Muster", email="a@m.de")
        Organization.objects.filter(pk=org.pk).update(contact=contact)
        # Vor dem Commit geht nichts hinaus.
        assert not WebhookDelivery.objects.filter(event="crm.organization.created").exists()
    created = sent("crm.organization.created")
    assert len(created) == 1 and created[0]["name"] == "Muster GmbH" and created[0]["id"] == str(org.pk)
    assert sent("crm.contact.created")[0]["email"] == "a@m.de"
    # Das alte Ereignis (bis CRM 1.0): der Inhalt der Organisation mit den alten Schluesseln.
    alias = sent("crm.lead.created")
    assert len(alias) == 1
    assert {k: v for k, v in alias[0].items() if k not in ("title", "organization_id", "organization_name")} \
        == created[0]
    assert (alias[0]["title"], alias[0]["organization_id"], alias[0]["organization_name"]) == (
        "Muster GmbH", str(org.pk), "Muster GmbH")

    with django_capture_on_commit_callbacks(execute=True):
        org.refresh_from_db()
        org.status = "kunde"
        org.save()
        org.city = "Bonn"  # keine Statusaenderung - kein Ereignis
        org.save()
    changed = sent("crm.organization.status_changed")
    assert len(changed) == 1
    assert changed[0]["status_from"] == "lead" and changed[0]["status_to"] == "kunde"
    alias = sent("crm.lead.status_changed")
    assert len(alias) == 1 and alias[0]["id"] == str(org.pk) and alias[0]["status_to"] == "kunde"


def test_aktivitaeten_nur_von_menschen(abo, django_capture_on_commit_callbacks):
    org = Organization.objects.create(name="Muster GmbH")
    with django_capture_on_commit_callbacks(execute=True):
        Activity.objects.create(organization=org, kind=Activity.CALL, summary="Erstgespräch")
        Activity.objects.create(organization=org, kind=Activity.CHANGE, summary="geändert")
    data = sent("crm.activity.created")
    assert [d["summary"] for d in data] == ["Erstgespräch"]
    assert "lead_id" not in data[0]


def test_nichts_waehrend_des_imports(abo, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True), importing():
        org = Organization.objects.create(name="Import GmbH")
        Contact.objects.create(organization=org, last_name="Import")
        org.status = "kunde"
        org.save()
    assert not WebhookDelivery.objects.exists()


def test_ereignisse_tragen_ihr_unternehmen(db, django_capture_on_commit_callbacks):
    """
    Stufe 6 (Core 1.3.5): Organisation, Kontakt und Chronik melden `company_id` - der Ereignisspeicher ordnet
    sie damit zu, und die KPI eines anderen Unternehmens sieht sie nicht (Titel, Mail-Adressen).
    """
    from core.backend.database import companies
    from core.backend.platform.models import Company, EventRecord

    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with django_capture_on_commit_callbacks(execute=True):
        org = Organization.objects.create(name="Muster GmbH", company=zweite)
        contact = Contact.objects.create(organization=org, first_name="Anna", email="a@m.de")
        Activity.objects.create(organization=org, contact=contact, kind=Activity.NOTE, summary="Notiz")
    found = dict(EventRecord.objects.values_list("kind", "company_id"))
    assert found == {"crm.organization.created": zweite.pk, "crm.contact.created": zweite.pk,
                     "crm.lead.created": zweite.pk, "crm.activity.created": zweite.pk}
    assert companies.first_company().pk != zweite.pk
