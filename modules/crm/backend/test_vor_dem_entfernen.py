"""
CRM 0.7, vor dem Entfernen der Leads - was davon an der Organisation bleibt (seit CRM 0.9 ohne Leads):
`LeadAlias` und die Weiterleitung von `/crm/lead/<id>`, die NocoDB-Zeilen an der Organisation, abweichende
Merkmale unter `merged`, `organization_*` in `public/`.
"""

import uuid
from datetime import timedelta

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from .backup_io import _attributes
from .models import Activity, Contact, LeadAlias, Organization
from .rollup import deviating, org_external_data

T0 = timezone.now()
NIRGENDS = "00000000-0000-0000-0000-000000000000"
ROWS = [{"Id": 1, "KontaktID": 10012, "Organisations-URL": "muster-10012"},
        {"Id": 2, "KontaktID": 10007, "Telefon": "030 1"}]


@pytest.fixture
def firma(db):
    org = Organization.objects.create(name="Muster GmbH", status="quali_call", external_data={"rows": ROWS})
    anna = Contact.objects.create(organization=org, first_name="Anna", last_name="Muster", external_id="1")
    ben = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster", external_id="2")
    # Zwei alte Leads der Organisation - seit CRM 0.9 nur noch ihre Kennungen.
    a = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=org).lead_id
    b = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=org).lead_id
    return org, a, b


# --- LeadAlias -----------------------------------------------------------------------


def test_organization_for_lead_ueber_den_alias(firma):
    from modules.crm.public import organization_for_lead

    org, a, _ = firma
    assert organization_for_lead(a) == str(org.pk)
    assert organization_for_lead(str(a)) == str(org.pk)
    assert organization_for_lead(NIRGENDS) is None
    assert organization_for_lead("kaputt") is None
    assert organization_for_lead("") is None
    assert organization_for_lead(None) is None


def test_weiterleitung_von_crm_lead_ueber_den_alias(client, firma):
    org, a, _ = firma
    pfad = f"/api/crm/lead-aliases/{a}"
    assert client.get(pfad).status_code in (401, 403)  # nur angemeldet
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get(pfad).json() == {"organization_id": str(org.pk)}
    assert client.get(f"/api/crm/lead-aliases/{NIRGENDS}").status_code == 404
    assert client.get("/api/crm/lead-aliases/kaputt").status_code == 404
    # Die alte Route gibt es nicht mehr.
    assert client.get(f"/api/crm/leads/{a}/organization").status_code == 404


def test_set_lead_status_gibt_es_nicht_mehr():
    from modules.crm import public

    for name in ("Lead", "LEAD_STATUSES", "visible_leads", "lead_summary", "lead_from_form", "lead_outcomes",
                 "set_lead_attributes", "set_lead_status", "lead_status_changed"):
        assert not hasattr(public, name), name


# --- NocoDB-Zeilen an der Organisation ------------------------------------------------


def test_nocodb_werte_von_der_organisation(firma):
    from modules.crm.public import external_value_of_organization, organization_by_external_value

    org, a, b = firma
    assert organization_by_external_value("Organisations-URL", "MUSTER-10012") == str(org.pk)
    # Auch in der zweiten Zeile gefunden - nicht nur in der ersten.
    assert organization_by_external_value("Telefon", "030 1") == str(org.pk)
    assert organization_by_external_value("Telefon", "nichts") is None
    assert organization_by_external_value("", "x") is None
    assert organization_by_external_value("Telefon", "") is None
    assert organization_by_external_value("a__b", "x") is None
    assert external_value_of_organization(org.pk, "KontaktID") == "10012"
    assert external_value_of_organization(org.pk, "Telefon") == "030 1"
    assert external_value_of_organization(org.pk, "") == ""
    assert external_value_of_organization("kaputt", "Telefon") == ""


def test_nocodb_suche_die_kleinste_nummer_zuerst(firma):
    from modules.crm.public import organization_by_external_value

    org, _, _ = firma
    # In derselben Zeile (`rows.1`) - sonst gewinnt die fruehere Zeile.
    Organization.objects.create(name="Spaeter", external_data={"rows": [{"Id": 9}, {"Telefon": "030 1"}]})
    assert organization_by_external_value("Telefon", "030 1") == str(org.pk)


def test_external_data_nur_lesbar_ueber_api_db(client, firma):
    org, _, _ = firma
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    zeile = client.get(f"/api/db/crm_organizations?id=eq.{org.pk}").json()[0]
    assert [row["Id"] for row in zeile["external_data"]["rows"]] == [1, 2]
    client.patch(f"/api/db/crm_organizations?id=eq.{org.pk}", data={"external_data": {"rows": []}},
                 content_type="application/json")
    org.refresh_from_db()
    assert len(org.external_data["rows"]) == 2


# --- Abweichende Merkmale unter `merged` ----------------------------------------------


def test_abweichende_werte_je_schluessel():
    leads = [
        {"status": "lead", "updated_at": T0, "attributes": {"k.a": "x", "k.b": "1"}},
        {"status": "kunde", "updated_at": T0 - timedelta(days=1), "attributes": {"k.a": "y", "merged": {"k.a": ["z"]}}},
        {"status": "lead", "updated_at": T0 - timedelta(days=2), "attributes": {"k.a": "x"}},
    ]
    assert deviating(leads, {"k.a": "y", "k.b": "1"}) == {"k.a": ["x"]}
    assert deviating(leads, {"k.a": "y"}, keys={"k.b"}) == {"k.b": ["1"]}
    assert org_external_data([{"status": "lead", "external_data": {}}]) == {}


def test_sicherung_behaelt_merged():
    assert _attributes({"k.a": "x", "merged": {"k.a": ["y", 3, None, ""], "k.b": "kein text"}, "leer": ""}) == {
        "k.a": "x", "merged": {"k.a": ["y", "3"]}}
    assert _attributes({"merged": "kaputt"}) == {}


# --- organization_from_form und organization_outcomes ---------------------------------


def test_organization_from_form(db):
    from modules.crm.public import organization_from_form

    chefin = get_user_model().objects.create_user("chefin", is_staff=True)
    erste = organization_from_form(user=chefin, first_name="Clara", last_name="Weiß", company="Beispiel GmbH",
                                   email="clara@beispiel.de", message="Hallo", source="Webseite")
    assert erste["created"] is True and erste["organization_id"] and erste["contact_id"]
    assert "lead_id" not in erste
    org = Organization.objects.get(name="Beispiel GmbH")
    assert str(org.pk) == erste["organization_id"]
    # Eine neue Organisation steht auf „Lead“, mit Quelle und der Person als Ansprechpartner.
    assert (org.status, org.source, str(org.contact_id)) == ("lead", "Webseite", erste["contact_id"])
    # Eine zweite Person derselben Firma: dieselbe Organisation, ein eigener Kontakt; der Ansprechpartner bleibt.
    zweite = organization_from_form(user=chefin, first_name="Dora", company="beispiel gmbh", email="dora@beispiel.de")
    assert zweite["organization_id"] == erste["organization_id"] and zweite["contact_id"] != erste["contact_id"]
    org.refresh_from_db()
    assert str(org.contact_id) == erste["contact_id"]
    # Dieselbe Person noch einmal: keine neue, eine Notiz an ihrer Organisation.
    nochmal = organization_from_form(user=chefin, email="CLARA@beispiel.de", message="Noch einmal")
    assert (nochmal["created"], nochmal["organization_id"], nochmal["contact_id"]) == (
        False, erste["organization_id"], erste["contact_id"])
    assert Activity.objects.filter(organization_id=erste["organization_id"], kind=Activity.NOTE).count() == 2
    assert Contact.objects.count() == 2
    with pytest.raises(ValueError):
        organization_from_form(user=chefin)


def test_organization_outcomes(firma):
    from modules.crm.public import organization_outcomes, set_organization_status

    org, a, _ = firma
    assert organization_outcomes([org.pk]) == {str(org.pk): {"status": "quali_call", "appointment": False,
                                                            "customer": False}}
    set_organization_status(org.pk, "kunde")
    Activity.objects.create(organization=org, kind=Activity.CALL, appointment=True)
    assert organization_outcomes([org.pk])[str(org.pk)] == {"status": "kunde", "appointment": True, "customer": True}
    assert organization_outcomes([]) == {}
    assert organization_outcomes([NIRGENDS]) == {}
    assert organization_outcomes(["kaputt"]) == {}


def test_alias_ist_kein_fremdschluessel_auf_den_lead():
    """Sonst ginge die Kennung mit dem Lead - und mit dem Lead-Modell in CRM 0.9."""
    field = django_apps.get_model("crm", "LeadAlias")._meta.get_field("lead_id")
    assert not field.is_relation and field.primary_key
