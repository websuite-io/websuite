"""CRM 0.7, Stufe 1: die Organisation fuehrt den Status - die Regel und die Wege (seit CRM 0.9 ohne Leads)."""

import json
from datetime import timedelta
from io import StringIO

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from core.backend.database.errors import DataRuleError
from core.backend.platform import events
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import WebhookDelivery

from .events import organization_status_changed
from .models import STATUSES, Activity, Contact, Organization
from .rollup import RANK, org_values
from .signals import importing

T0 = timezone.now()


def lead(status, *, contact=None, source="", assigned=None, contacted=None, minutes=0):
    return {"status": status, "contact_id": contact, "source": source, "assigned_to_id": assigned,
            "last_contacted_at": contacted, "updated_at": T0 + timedelta(minutes=minutes)}


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


# --- Die Regel ----------------------------------------------------------------


def test_rangfolge_kennt_jeden_status_genau_einmal():
    assert sorted(RANK) == sorted(value for value, _ in STATUSES)


@pytest.mark.parametrize("statuses, expected", [
    (["lead", "quali_call"], "quali_call"),
    (["closing_call", "closing_call_followup", "mehrwert_call"], "closing_call_followup"),
    (["closing_call_followup", "gekuendigt"], "gekuendigt"),
    (["kunde", "partner", "gekuendigt"], "kunde"),
    (["unqualifiziert", "lead"], "lead"),
    (["unqualifiziert", "doppelt"], "unqualifiziert"),
    (["defekt", "doppelt", "defekt"], "doppelt"),
    (["defekt"], "defekt"),
])
def test_der_am_weitesten_gekommene_gewinnt(statuses, expected):
    assert org_values([lead(s, minutes=i) for i, s in enumerate(statuses)])["status"] == expected


def test_ohne_leads_kein_ergebnis():
    assert org_values([]) is None


def test_ansprechpartner_quelle_zustaendig_und_kontakt():
    leads = [
        lead("kunde", contact="A", minutes=1),
        lead("kunde", contact="B", source="", minutes=5),  # Gleichstand: der zuletzt geaenderte
        lead("lead", contact="C", source="Messe", assigned=7, contacted=T0 + timedelta(days=2), minutes=9),
        lead("quali_call", source="Alt", assigned=3, contacted=T0, minutes=0),
    ]
    values = org_values(leads)
    assert values["status"] == "kunde"
    assert values["contact_id"] == "B"
    # Der Gewinner hat keine Quelle und niemanden zustaendig - dann der juengste mit Wert.
    assert values["source"] == "Messe" and values["assigned_to_id"] == 7
    assert values["last_contacted_at"] == T0 + timedelta(days=2)


def test_quelle_vom_gewinner_vor_dem_juengsten():
    values = org_values([lead("kunde", source="Empfehlung", minutes=0), lead("lead", source="Messe", minutes=9)])
    assert values["source"] == "Empfehlung"


# --- Die Organisation ---------------------------------------------------------------


@pytest.fixture
def firma(db):
    org = Organization.objects.create(name="Muster GmbH", status="quali_call")
    anna = Contact.objects.create(organization=org, first_name="Anna", last_name="Muster")
    ben = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster")
    Organization.objects.filter(pk=org.pk).update(contact=anna)
    org.refresh_from_db()
    return org, anna, ben


@pytest.fixture
def gemeldet():
    seen = []

    def hoeren(sender, organization_id, company_id, old, new, **kwargs):
        seen.append((organization_id, company_id, old, new))

    organization_status_changed.connect(hoeren, dispatch_uid="test_org_status")
    yield seen
    organization_status_changed.disconnect(dispatch_uid="test_org_status")


def test_statuswechsel_steht_in_der_chronik_und_wird_gemeldet(firma, gemeldet, django_capture_on_commit_callbacks):
    org, anna, ben = firma
    vorher = Activity.objects.filter(kind=Activity.STATUS_CHANGE).count()
    with django_capture_on_commit_callbacks(execute=True):
        org.status = "kunde"
        org.save()
    assert gemeldet == [(str(org.pk), str(org.company_id), "quali_call", "kunde")]
    # Ein Eintrag in der Chronik - an der Organisation.
    assert Activity.objects.filter(kind=Activity.STATUS_CHANGE).count() - vorher == 1
    eintrag = Activity.objects.filter(kind=Activity.STATUS_CHANGE).order_by("-created_at").first()
    assert (eintrag.organization_id, eintrag.status_from, eintrag.status_to) == (org.pk, "quali_call", "kunde")


def test_ohne_commit_keine_meldung(firma, gemeldet, django_capture_on_commit_callbacks):
    org, anna, ben = firma
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        org.status = "kunde"
        org.save()
    assert gemeldet == [] and callbacks


def test_quelle_und_zustaendig_ein_eintrag(firma):
    org, anna, ben = firma
    chef = get_user_model().objects.create_user("chef")
    org.source, org.assigned_to = "Messe", chef
    org.save()
    eintrag = Activity.objects.get(kind=Activity.CHANGE)
    assert eintrag.changes == {"source": ["", "Messe"], "assigned_to_id": ["", str(chef.pk)]}


def test_herabstufen_bleibt_stehen(firma):
    org, anna, ben = firma
    org.status = "unqualifiziert"
    org.save()
    org.refresh_from_db()
    assert org.status == "unqualifiziert"


def test_unbekannter_status_wird_abgelehnt(db):
    with pytest.raises(DataRuleError):
        Organization.objects.create(name="X", status="erfunden")


def test_ansprechpartner_einer_anderen_organisation(firma):
    org, a, b = firma
    fremd = Contact.objects.create(organization=Organization.objects.create(name="Fremd"), last_name="F")
    org.contact = fremd
    with pytest.raises(DataRuleError):
        org.save()


def test_anruf_setzt_zuletzt_kontaktiert(firma):
    org, anna, ben = firma
    when = timezone.now() - timedelta(hours=1)
    Activity.objects.create(organization=org, contact=anna, kind=Activity.CALL, occurred_at=when)
    org.refresh_from_db()
    assert org.last_contacted_at == when
    # Ein aelterer Anruf schiebt nichts zurueck.
    Activity.objects.create(organization=org, kind=Activity.CALL, occurred_at=when - timedelta(days=1))
    org.refresh_from_db()
    assert org.last_contacted_at == when


def test_import_meldet_keinen_statuswechsel(firma, gemeldet, django_capture_on_commit_callbacks):
    org, anna, ben = firma
    with django_capture_on_commit_callbacks(execute=True), importing():
        neu = Organization.objects.create(name="Import GmbH", status="kunde")
        org.status = "kunde"
        org.save()
    neu.refresh_from_db()
    assert neu.status == "kunde"
    assert gemeldet == []
    # Die Chronik schreibt den Wechsel trotzdem - nur „angelegt“ faellt beim Import weg.
    assert Activity.objects.filter(organization=org, kind=Activity.STATUS_CHANGE).exists()
    assert not Activity.objects.filter(organization=neu).exists()


def test_set_organization_status(firma):
    from modules.crm.public import ORGANIZATION_STATUSES, organization_summary, set_organization_status

    org, anna, ben = firma
    assert ORGANIZATION_STATUSES == tuple(STATUSES)
    assert set_organization_status(org.pk, "partner") is True
    assert set_organization_status(org.pk, "partner") is False
    assert organization_summary(org.pk)["status"] == "partner"
    assert Activity.objects.filter(organization=org, kind=Activity.STATUS_CHANGE, status_to="partner").count() == 1
    assert set_organization_status("kaputt", "partner") is False
    with pytest.raises(ValueError):
        set_organization_status(org.pk, "erfunden")


# --- API, Webhook, MCP, Sicherung ----------------------------------------------------


@pytest.fixture
def anna(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


def patch(client, pk, row):
    return client.patch(f"/api/db/crm_organizations?id=eq.{pk}", data=json.dumps(row),
                        content_type="application/json")


def test_api_status_und_ansprechpartner(anna, firma):
    org, a, b = firma
    response = patch(anna, org.pk, {"status": "kunde", "contact_id": str(b.pk)})
    assert response.status_code == 200, response.content
    row = response.json()[0]
    assert (row["status"], row["contact_first_name"]) == ("kunde", "Ben")

    fremd = Contact.objects.create(organization=Organization.objects.create(name="Fremd"), last_name="F")
    assert patch(anna, org.pk, {"contact_id": str(fremd.pk)}).status_code == 400
    assert patch(anna, org.pk, {"status": "erfunden"}).status_code == 400

    rows = anna.get("/api/db/crm_organizations?status=eq.kunde&order=last_contacted_at.desc").json()
    assert [r["id"] for r in rows] == [str(org.pk)]
    chef = get_user_model().objects.get(username="anna")
    assert patch(anna, org.pk, {"assigned_to_id": chef.pk}).status_code == 200
    rows = anna.get(f"/api/db/crm_organizations?assigned_to_id=eq.{chef.pk}&order=status.asc").json()
    assert rows[0]["assigned_to_username"] == "anna"
    assert [r["name"] for r in anna.get("/api/db/crm_organizations?q=Ben").json()] == ["Muster GmbH"]


def test_api_ohne_anmeldung(client, firma):
    org, a, b = firma
    assert patch(client, org.pk, {"status": "kunde"}).status_code in (401, 403)


def test_webhook_statuswechsel(firma, django_capture_on_commit_callbacks):
    org, a, b = firma
    events.subscribe("https://hooks.example.org/in",
                     ["crm.organization.status_changed", "crm.lead.status_changed"], label="n8n")

    def sent(name):
        return [d.payload["data"] for d in WebhookDelivery.objects.filter(event=name).order_by("created_at")]

    with django_capture_on_commit_callbacks(execute=True):
        org.status = "kunde"
        org.save()
    data = sent("crm.organization.status_changed")
    assert len(data) == 1 and (data[0]["status_from"], data[0]["status_to"]) == ("quali_call", "kunde")
    # Das alte Ereignis (bis CRM 1.0) kommt mit - mit dem Inhalt der Organisation.
    alias = sent("crm.lead.status_changed")
    assert len(alias) == 1
    assert (alias[0]["id"], alias[0]["organization_id"], alias[0]["title"]) == (str(org.pk), str(org.pk), "Muster GmbH")
    assert (alias[0]["status_from"], alias[0]["status_to"]) == ("quali_call", "kunde")


def test_mcp_zeigt_den_status(firma):
    from .mcp_tools import crm_get_organization

    org, a, b = firma
    out = crm_get_organization(None, {"organization_id": str(org.pk)})
    assert out["status"] == "quali_call" and out["contact_id"] == str(a.pk)


def sicherung(user):
    return {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in export_tables(user)}


def test_sicherung_rundlauf(firma):
    org, a, b = firma
    user = get_user_model().objects.create_user("anna")
    org.status, org.source, org.contact = "kunde", "Messe", b
    org.save()
    data = sicherung(user)
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)

    restore_atomically(user, data, lambda path: None)
    org = Organization.objects.get()
    assert (org.status, org.source, org.contact.first_name) == ("kunde", "Messe", "Ben")


def test_demo_daten_haben_ihren_status(db):
    get_user_model().objects.create_user("dustin")
    call_command("crm_demo", "--user", "dustin", stdout=StringIO())
    status = dict(Organization.objects.values_list("name", "status"))
    assert status == {
        "Bäckerei Sonnenschein GmbH": "quali_call",
        "Sportverein Grün-Weiß e.V.": "closing_call",
        "Müller & Söhne Elektro": "kunde",
    }
    assert Organization.objects.get(name="Müller & Söhne Elektro").contact.first_name == "Anna"


def test_migration_ist_angemeldet():
    assert apps.get_app_config("crm").get_model("Organization")._meta.get_field("status").db_index
