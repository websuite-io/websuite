"""
Die Herkunft haengt an der Organisation (seit CRM 0.7), die Person, die schrieb, ist `contact` (seit CRM 0.9
statt des Leads): Webhook, Uebersicht je Organisation, Abfrage ueber `/api/db`, Sicherung.
"""

import uuid
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.platform.backup import restore_atomically

from .models import Attribution, FormHook
from .test_kampagnen import EINSENDUNG, senden

Contact, LeadAlias, Organization = (apps.get_model("crm", name) for name in ("Contact", "LeadAlias", "Organization"))


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


@pytest.fixture
def formular(db):
    return FormHook.objects.create(name="Kontakt", user=get_user_model().objects.create_user("ersteller", is_staff=True))


def person(email, kampagne="herbst", firma="Beispiel GmbH"):
    payload = {**EINSENDUNG, "meta": {"attribution": {"utm_source": "facebook", "utm_campaign": kampagne}}}
    payload["data"] = {**EINSENDUNG["data"], "a3": {"name": "E-Mail", "value": email},
                       "a4": {"name": "Firma", "value": firma}}
    return payload


def test_webhook_setzt_organisation_und_person(client, formular):
    daten = senden(client, formular, EINSENDUNG).json()
    herkunft = Attribution.objects.get(pk=daten["attribution_id"])
    assert str(herkunft.organization_id) == daten["organization_id"]
    assert str(herkunft.contact_id) == daten["contact_id"]
    assert Contact.objects.get(pk=daten["contact_id"]).organization_id == herkunft.organization_id


def test_herkunft_bleibt_wenn_die_person_geht(client, formular):
    daten = senden(client, formular, EINSENDUNG).json()
    Contact.all_objects.filter(pk=daten["contact_id"]).hard_delete()
    herkunft = Attribution.objects.get(pk=daten["attribution_id"])
    assert herkunft.contact_id is None and str(herkunft.organization_id) == daten["organization_id"]
    # Geht die Organisation endgueltig, geht die Herkunft mit; im Papierkorb (Core 1.3.8) bleibt sie fuer
    # das Wiederherstellen.
    Organization.objects.filter(pk=daten["organization_id"]).delete()
    assert Attribution.objects.filter(pk=daten["attribution_id"]).exists()
    Organization.all_objects.filter(pk=daten["organization_id"]).hard_delete()
    assert not Attribution.objects.filter(pk=daten["attribution_id"]).exists()


def test_uebersicht_zaehlt_je_organisation(admin, formular):
    """Zwei Personen derselben Kunden-Organisation sind ein Lead und ein Kunde, nicht zwei."""
    from modules.crm.public import set_organization_status

    erste = senden(admin, formular, person("anna@beispiel.de")).json()
    zweite = senden(admin, formular, person("ben@beispiel.de")).json()
    assert erste["organization_id"] == zweite["organization_id"] and erste["contact_id"] != zweite["contact_id"]
    senden(admin, formular, person("cleo@andere.de", firma="Andere AG"))
    set_organization_status(erste["organization_id"], "kunde")

    zeile = {z["key"]: z for z in admin.get("/api/kampagnen/overview?days=30").json()["rows"]}["herbst"]
    assert (zeile["leads"], zeile["customers"]) == (2, 1)


def test_uebersicht_erster_kontakt_der_organisation(admin, formular):
    """Schreibt spaeter eine zweite Person ueber eine andere Kampagne, zaehlt die Firma weiter fuer die erste."""
    erste = senden(admin, formular, person("anna@beispiel.de", "herbst")).json()
    Attribution.objects.filter(pk=erste["attribution_id"]).update(created_at=timezone.now() - timedelta(days=1))
    senden(admin, formular, person("ben@beispiel.de", "winter"))
    zeilen = {z["key"]: z for z in admin.get("/api/kampagnen/overview?days=30").json()["rows"]}
    assert zeilen["herbst"]["leads"] == 1 and "winter" not in zeilen


def test_uebersicht_erster_kontakt_vor_dem_zeitraum_zaehlt_nicht(admin, formular):
    """Kam die erste Einsendung vor dem Zeitraum, zaehlt eine spaetere darin nicht als neuer Lead (auch nicht im Jahr davor)."""
    erste = senden(admin, formular, person("anna@beispiel.de", "herbst")).json()
    Attribution.objects.filter(pk=erste["attribution_id"]).update(created_at=timezone.now() - timedelta(days=40))
    senden(admin, formular, person("ben@beispiel.de", "winter"))
    assert admin.get("/api/kampagnen/overview?days=30").json()["rows"] == []
    zeilen = {z["key"]: z for z in admin.get("/api/kampagnen/overview?days=90").json()["rows"]}
    assert zeilen["herbst"]["leads"] == 1 and "winter" not in zeilen


def test_herkunft_einer_organisation_ueber_api_db(admin, formular):
    erste = senden(admin, formular, person("anna@beispiel.de")).json()
    senden(admin, formular, person("ben@beispiel.de", "winter"))
    senden(admin, formular, person("cleo@andere.de", firma="Andere AG"))
    zeilen = admin.get(f"/api/db/kampagnen_attributions?organization_id=eq.{erste['organization_id']}"
                       "&order=created_at").json()
    assert [z["utm_campaign"] for z in zeilen] == ["herbst", "winter"]
    assert {z["organization_name"] for z in zeilen} == {"Beispiel GmbH"}
    assert zeilen[0]["organization_status"] == "lead"


def test_herkunft_nur_mit_recht(client, formular):
    daten = senden(client, formular, EINSENDUNG).json()
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    antwort = client.get(f"/api/db/kampagnen_attributions?organization_id=eq.{daten['organization_id']}")
    assert antwort.status_code == 403


def test_public_organization_attributions(client, formular):
    import modules.kampagnen.public as public

    daten = senden(client, formular, EINSENDUNG).json()
    rows = public.organization_attributions(daten["organization_id"])
    assert [(r["organization_id"], r["contact_id"]) for r in rows] == [(daten["organization_id"], daten["contact_id"])]
    assert "lead_id" not in rows[0]
    assert public.organization_attributions("kaputt") == []
    assert not hasattr(public, "lead_attributions")


def test_sicherung_mit_organisation_und_alte_nur_mit_lead(admin, db):
    """Eine alte Sicherung kennt nur `lead_id` - zugeordnet ueber die alte Lead-Kennung (`LeadAlias`)."""
    chefin = get_user_model().objects.get(username="chefin")
    org = Organization.objects.create(name="Acme")
    person = Contact.objects.create(organization=org, first_name="Ina")
    fremd = Contact.objects.create(organization=Organization.objects.create(name="Andere"), first_name="Ole")
    alias = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=org)
    neu = {"id": str(uuid.uuid4()), "organization_id": str(org.pk), "contact_id": str(person.pk), "utm_source": "x"}
    alt = {"id": str(uuid.uuid4()), "lead_id": str(alias.lead_id), "utm_source": "y"}  # vor CRM 0.7
    falsch = {"id": str(uuid.uuid4()), "organization_id": str(org.pk), "contact_id": str(fremd.pk)}
    ohne = {"id": str(uuid.uuid4()), "lead_id": str(uuid.uuid4())}
    restore_atomically(chefin, {"kampagnen_attributions": [neu, alt, falsch, ohne]}, lambda path: None)
    assert (Attribution.objects.get(pk=neu["id"]).organization_id, Attribution.objects.get(pk=neu["id"]).contact_id) == (
        org.pk, person.pk)
    assert (Attribution.objects.get(pk=alt["id"]).organization_id, Attribution.objects.get(pk=alt["id"]).contact_id) == (
        org.pk, None)
    # Eine Person einer anderen Organisation wird nicht verknuepft.
    assert Attribution.objects.get(pk=falsch["id"]).contact_id is None
    assert not Attribution.objects.filter(pk=ohne["id"]).exists()


def test_seite_heisst_einsendungen_alte_adresse_bleibt():
    """Die Seite „Leads je Kampagne“ heisst „Einsendungen“; `/kampagnen/leads` leitet weiter."""
    from pathlib import Path

    routes = Path(__file__).resolve().parents[1] / "routes"
    assert "SubmissionsPage.svelte" in (routes / "einsendungen" / "+page.svelte").read_text()
    assert "LeadsRedirect.svelte" in (routes / "leads" / "+page.svelte").read_text()


def test_uebersicht_je_unternehmen_wie_mit_liste(admin, formular, monkeypatch):
    """
    Leistungstest 30.10.2026: die Uebersicht gibt dem CRM die Kennungen als Unterabfrage. Das Ergebnis ist
    dasselbe wie mit der Liste der ersten Kontakte - je Unternehmen der Einsendung, mit Papierkorb und
    erstem Kontakt vor dem Zeitraum.
    """
    from core.backend.database import companies
    from core.backend.platform.models import Company
    from modules.crm.public import set_organization_status

    from . import overview

    erste_firma = companies.first_company()
    zweite_firma = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    a = senden(admin, formular, person("anna@beispiel.de", "herbst")).json()["organization_id"]
    b = senden(admin, formular, person("ben@andere.de", "winter", firma="Andere AG")).json()["organization_id"]
    c = senden(admin, formular, person("cleo@dritte.de", "herbst", firma="Dritte KG")).json()["organization_id"]
    alt = senden(admin, formular, person("dora@alt.de", "alt", firma="Alt OHG")).json()["organization_id"]
    Attribution.objects.filter(organization_id=alt).update(created_at=timezone.now() - timedelta(days=40))
    Attribution.objects.create(organization_id=alt, company=erste_firma, utm_campaign="spaeter")
    # Dieselbe Firma schreibt auch an OpenMoto - dort ist sie Kunde, im ersten Unternehmen nicht.
    Attribution.objects.create(organization_id=a, company=zweite_firma, utm_campaign="om", utm_source="om")
    set_organization_status(a, "kunde", company=zweite_firma.pk)
    set_organization_status(b, "kunde")
    Organization.objects.filter(pk=c).delete()  # Papierkorb

    neu = {by: overview.build(30, by) for by in ("campaign", "source")}
    echt = overview.organization_outcomes
    monkeypatch.setattr(overview, "organization_outcomes",
                        lambda ids, company=None: echt([row["organization_id"] for row in ids], company))
    for by, daten in neu.items():
        alt_daten = overview.build(30, by)
        assert [z for z in daten["rows"]] == alt_daten["rows"] and daten["totals"] == alt_daten["totals"]
    zeilen = {z["key"]: z for z in neu["campaign"]["rows"]}
    assert (zeilen["om"]["leads"], zeilen["om"]["customers"]) == (1, 1)
    assert (zeilen["herbst"]["leads"], zeilen["herbst"]["customers"]) == (1, 0)
    assert (zeilen["winter"]["leads"], zeilen["winter"]["customers"]) == (1, 1)
    assert "spaeter" not in zeilen and "alt" not in zeilen
