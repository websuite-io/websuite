"""Besucher aus Umami: Weg der Organisation (zwischengespeichert), Besucher in der Uebersicht, aus heisst aus."""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from . import journey, provider
from .models import LeadJourney

WEG = {"events": [
    {"at": "2026-10-18T09:00:00Z", "path": "/", "query": "utm_source=facebook&utm_campaign=herbst",
     "referrer": "facebook.com", "kind": "pageview", "name": "", "visit": "b1", "site": "B"},
    {"at": "2026-10-18T09:03:00Z", "path": "/kontakt", "query": "", "referrer": "",
     "kind": "event", "name": "Formular abgeschickt", "visit": "b1", "site": "B"},
    {"at": "2026-10-19T10:00:00Z", "path": "/preise", "query": "", "referrer": "google.com",
     "kind": "pageview", "name": "", "visit": "b2", "site": "B"},
], "errors": []}


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


def organisation_mit_einsendung(visitor_id: str):
    """Eine Organisation mit einer Einsendung ihrer Person - ueber die App-Registry, importiert wird aus dem
    CRM nur `public/`."""
    user = get_user_model().objects.create_user(f"ersteller-{visitor_id or 'ohne'}", is_staff=True)
    org = apps.get_model("crm", "Organization").objects.create(user=user, name="Acme")
    person = apps.get_model("crm", "Contact").objects.create(user=user, organization=org, first_name="Ina")
    form = apps.get_model("kampagnen", "FormHook").objects.create(name="Kontakt", user=user)
    apps.get_model("kampagnen", "Attribution").objects.create(
        user=user, organization=org, contact=person, form=form, form_name="Kontakt", utm_campaign="herbst",
        visitor_id=visitor_id)
    return org


def test_weg_der_organisation_wird_zwischengespeichert(admin, monkeypatch):
    aufrufe = []
    monkeypatch.setattr(journey, "visitor_journey", lambda visitor, start, end: aufrufe.append(visitor) or WEG)
    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "1"}])
    org = organisation_mit_einsendung("v-42")

    daten = admin.get(f"/api/kampagnen/journey/organisation/{org.pk}").json()
    assert daten["has_visitor"] and len(daten["events"]) == 3 and len(daten["requests"]) == 1
    assert daten["summary"] | {} == {**daten["summary"], "visits": 2, "pageviews": 2, "events": 1,
                                     "sources": ["facebook.com", "facebook", "google.com"], "campaigns": ["herbst"]}
    admin.get(f"/api/kampagnen/journey/organisation/{org.pk}")
    assert aufrufe == ["v-42"]  # zweites Mal aus dem Zwischenspeicher
    admin.get(f"/api/kampagnen/journey/organisation/{org.pk}?refresh=true")
    assert aufrufe == ["v-42", "v-42"]
    assert list(LeadJourney.objects.values_list("organization_id", flat=True)) == [org.pk]


def test_weg_der_organisation_legt_ihre_personen_zusammen(admin, monkeypatch):
    """Die Organisationsseite zeigt den Weg aller Personen, die schrieben - doppelte Schritte einmal."""
    aufrufe = []
    monkeypatch.setattr(journey, "visitor_journey", lambda visitor, start, end: aufrufe.append(visitor) or WEG)
    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "1"}])
    org = organisation_mit_einsendung("v-1")
    zweite = apps.get_model("crm", "Contact").objects.create(user=org.user, organization=org, first_name="Ben")
    apps.get_model("kampagnen", "Attribution").objects.create(
        user=org.user, organization=org, contact=zweite, form_name="Kontakt", utm_campaign="winter", visitor_id="v-2")

    daten = admin.get(f"/api/kampagnen/journey/organisation/{org.pk}").json()
    assert sorted(aufrufe) == ["v-1", "v-2"]
    assert daten["has_visitor"] and len(daten["requests"]) == 2 and len(daten["events"]) == 3
    assert [e["at"] for e in daten["events"]] == sorted(e["at"] for e in daten["events"])
    admin.get(f"/api/kampagnen/journey/organisation/{org.pk}")
    assert len(aufrufe) == 2  # je Organisation zwischengespeichert
    assert LeadJourney.objects.filter(organization=org).count() == 1
    assert admin.get("/api/kampagnen/journey/organisation/kaputt").status_code == 404


def test_weg_der_organisation_nur_mit_recht(client, db, monkeypatch):
    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "1"}])
    org = organisation_mit_einsendung("")
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get(f"/api/kampagnen/journey/organisation/{org.pk}").status_code == 403


def test_weg_ohne_besucher_kennung(admin, monkeypatch):
    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "1"}])
    org = organisation_mit_einsendung("")
    daten = admin.get(f"/api/kampagnen/journey/organisation/{org.pk}").json()
    assert daten["has_visitor"] is False and daten["events"] == []


def test_alte_adresse_je_lead_gibt_es_nicht_mehr(admin, monkeypatch):
    """Seit CRM 0.9: `/api/kampagnen/journey/{lead_id}` ist weg, auch fuer eine bekannte alte Lead-Kennung."""
    import uuid

    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "1"}])
    org = organisation_mit_einsendung("v-7")
    alias = apps.get_model("crm", "LeadAlias").objects.create(lead_id=uuid.uuid4(), organization=org)
    assert admin.get(f"/api/kampagnen/journey/{alias.lead_id}").status_code == 404
    assert not hasattr(journey, "for_lead")
    assert "lead" not in {field.name for field in LeadJourney._meta.get_fields()}


def test_besucher_in_der_uebersicht_und_aus_heisst_aus(admin, monkeypatch, settings):
    from core.backend.registry.state import ModuleState, write_state

    monkeypatch.setattr(provider, "umami_sites", lambda: [{"id": "1"}])
    monkeypatch.setattr(provider, "visitors_by_campaign", lambda start, end: {"herbst": 7})
    zeilen = admin.get("/api/kampagnen/overview?days=30").json()
    assert zeilen["umami"] is True and zeilen["totals"]["visitors"] == 7

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kampagnen.umami"})))
    zeilen = admin.get("/api/kampagnen/overview?days=30").json()
    assert zeilen["umami"] is False and zeilen["totals"]["visitors"] == 0
    assert admin.get("/api/kampagnen/journey/organisation/00000000-0000-0000-0000-000000000000").status_code == 404


def test_tabelle_bleibt():
    assert (LeadJourney._meta.db_table, LeadJourney._meta.app_label) == ("kampagnen_leadjourney", "kampagnen_umami")




def test_weg_nur_einer_sichtbaren_organisation(client, db, settings, tmp_path, monkeypatch):
    """Sicherheit: bei getrennter Kundenkartei gibt es den Weg einer Organisation eines fremden Unternehmens
    nicht (404) - auch mit dem Recht „Kampagnen: auswerten“, wie `/api/db` sie nicht zeigt."""
    from core.backend.database import companies
    from core.backend.platform.models import Company, CompanyMember
    from core.backend.registry.rights import with_entry, write_rights

    monkeypatch.setattr(journey, "umami_sites", lambda: [{"id": "B"}])
    monkeypatch.setattr(journey, "visitor_journey", lambda *a, **k: WEG)
    settings.DATA_DIR = tmp_path
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    anna = get_user_model().objects.create_user("anna", password="geheim123")
    CompanyMember.objects.create(user=anna, company=erste)
    write_rights(tmp_path, with_entry({}, "users", "anna", ["kampagnen.analytics"]))
    # Die Kundenkartei umstellen - ueber den Endpunkt des CRM (nur `crm/public` ist importierbar).
    admin = get_user_model().objects.create_user("kartei-admin", password="geheim123", is_staff=True)
    from django.test import Client as _Client
    verwaltung = _Client()
    assert verwaltung.login(username="kartei-admin", password="geheim123")
    antwort = verwaltung.put("/api/crm/settings", data='{"customer_file": "separate"}', content_type="application/json")
    assert antwort.status_code == 200, antwort.content
    fremd = organisation_mit_einsendung("v-9")
    apps.get_model("crm", "Organization").objects.filter(pk=fremd.pk).update(company=zweite)
    apps.get_model("kampagnen", "Attribution").objects.filter(organization=fremd).update(company=zweite)
    client.login(username="anna", password="geheim123")
    assert client.get(f"/api/kampagnen/journey/organisation/{fremd.pk}").status_code == 404
    eigene = organisation_mit_einsendung("v-8")
    assert client.get(f"/api/kampagnen/journey/organisation/{eigene.pk}").status_code == 200
    verwaltung.put("/api/crm/settings", data='{"customer_file": "shared"}', content_type="application/json")
