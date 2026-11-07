"""Das CRM ueber /api/db: gemeinsame Sicht, Kennungen, Chronik."""

import json

import pytest
from django.contrib.auth import get_user_model

from modules.crm.backend.models import Activity, Contact, Organization


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user(
        "ben", password="geheim123"
    )


def anmelden(client, name):
    assert client.login(username=name, password="geheim123")


def post(client, table, row):
    response = client.post(f"/api/db/{table}", data=json.dumps(row), content_type="application/json")
    assert response.status_code == 200, response.content
    return response.json()[0]


def patch(client, table, pk, row):
    return client.patch(f"/api/db/{table}?id=eq.{pk}", data=json.dumps(row), content_type="application/json")


def test_alle_konten_sehen_dieselben_organisationen(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme"})
    client.logout()

    anmelden(client, "ben")
    rows = client.get("/api/db/crm_organizations").json()
    assert [r["id"] for r in rows] == [org["id"]]
    assert patch(client, "crm_organizations", org["id"], {"assigned_to_id": konten[1].pk}).status_code == 200
    assert Organization.objects.get().assigned_to == konten[1]


def test_die_kennungen_folgen_dem_schema(client, konten):
    anmelden(client, "anna")
    erste = post(client, "crm_organizations", {"name": "Erste"})
    zweite = post(client, "crm_organizations", {"name": "Zweite"})
    assert (erste["display_id"], zweite["display_id"]) == ("O1", "O2")

    k1 = post(client, "crm_contacts", {"organization_id": zweite["id"], "last_name": "A"})
    k2 = post(client, "crm_contacts", {"organization_id": zweite["id"], "last_name": "B"})
    assert (k1["display_id"], k2["display_id"]) == ("O2M1", "O2M2")

    notiz = post(client, "crm_activities", {"organization_id": zweite["id"], "kind": "note", "notes": "x"})
    # KH1 und KH2 sind die beiden „Kontakt angelegt" - die Chronik zaehlt mit.
    assert notiz["display_id"] == "O2KH4"


def test_die_kennung_laesst_sich_nicht_setzen(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme", "display_id": "O99"})
    assert org["display_id"] == "O1"
    patch(client, "crm_organizations", org["id"], {"display_id": "O77"})
    assert Organization.objects.get().display_id == "O1"


def test_ein_statuswechsel_steht_in_der_chronik_mit_autor(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme"})
    client.logout()

    anmelden(client, "ben")
    assert patch(client, "crm_organizations", org["id"], {"status": "quali_call"}).status_code == 200
    eintrag = Activity.objects.get(kind="status_change")
    assert (eintrag.status_from, eintrag.status_to) == ("lead", "quali_call")
    assert eintrag.user == konten[1]
    assert str(eintrag.organization_id) == org["id"]


def test_ohne_aenderung_kein_eintrag(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme"})
    vorher = Activity.objects.count()
    patch(client, "crm_organizations", org["id"], {"name": "Acme"})
    assert Activity.objects.count() == vorher


def test_eine_aenderung_haelt_vorher_und_nachher_fest(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme", "city": "Berlin"})
    patch(client, "crm_organizations", org["id"], {"city": "Köln"})
    eintrag = Activity.objects.get(kind="change")
    assert eintrag.changes == {"city": ["Berlin", "Köln"]}


def test_ein_unbekannter_status_wird_abgelehnt(client, konten):
    anmelden(client, "anna")
    response = client.post(
        "/api/db/crm_organizations", data=json.dumps({"name": "Acme", "status": "erfunden"}),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_kontakt_einer_anderen_organisation_wird_abgelehnt(client, konten):
    anmelden(client, "anna")
    a = post(client, "crm_organizations", {"name": "A"})
    b = post(client, "crm_organizations", {"name": "B"})
    kontakt = post(client, "crm_contacts", {"organization_id": b["id"], "last_name": "X"})
    # Als Ansprechpartner einer anderen Organisation …
    assert patch(client, "crm_organizations", a["id"], {"contact_id": kontakt["id"]}).status_code == 400
    # … und in der Chronik.
    response = client.post(
        "/api/db/crm_activities",
        data=json.dumps({"organization_id": a["id"], "contact_id": kontakt["id"], "kind": "note"}),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_falsche_telefonnummer_wird_abgelehnt(client, konten):
    anmelden(client, "anna")
    response = client.post(
        "/api/db/crm_organizations",
        data=json.dumps({"name": "A", "phone_area": "030", "phone_number": "123"}),
        content_type="application/json",
    )
    assert response.status_code == 400
    assert "führende 0" in response.json()["detail"]


def test_ein_anruf_setzt_zuletzt_kontaktiert(client, konten):
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme"})
    post(client, "crm_activities", {
        "organization_id": org["id"], "kind": "call", "reached": True,
        "occurred_at": "2026-10-12T09:30:00+00:00", "duration_seconds": 95,
    })
    assert Organization.objects.get().last_contacted_at.isoformat().startswith("2026-10-12T09:30")


def test_ein_anruf_mit_fremdem_skript_wird_nicht_verknuepft(client, konten):
    """Seit CRM 0.8 ist `script_id` kein Fremdschluessel mehr - `/api/db` nimmt die Kennung gar nicht an."""
    from django.apps import apps

    Script = apps.get_model("scripts", "Script")  # nicht importiert: aus `scripts` nur `public`

    fremd = Script.objects.create(user=konten[1], title="Bens Skript")
    anmelden(client, "anna")
    org = post(client, "crm_organizations", {"name": "Acme"})
    response = client.post(
        "/api/db/crm_activities",
        data=json.dumps({"organization_id": org["id"], "kind": "call", "script_id": str(fremd.id)}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()[0]["script_id"] is None


def test_suche_und_filter_in_der_organisationsliste(client, konten):
    anmelden(client, "anna")
    post(client, "crm_organizations", {"name": "Acme", "city": "Berlin", "status": "kunde"})
    post(client, "crm_organizations", {"name": "Beta", "city": "Köln"})

    assert len(client.get("/api/db/crm_organizations?q=köln").json()) == 1
    assert len(client.get("/api/db/crm_organizations?status=in.(kunde,lead)").json()) == 2
    assert client.get("/api/db/crm_organizations?erfunden=eq.Acme").status_code == 400
    response = client.get("/api/db/crm_organizations?status=neq.kunde&count=exact&limit=1")
    assert response["X-Total-Count"] == "1"


def test_ohne_anmeldung_kein_crm(client, konten):
    assert client.get("/api/db/crm_organizations").status_code == 401
    # Die Tabelle der Leads gibt es seit CRM 0.9 nicht mehr.
    anmelden(client, "anna")
    assert client.get("/api/db/crm_leads").status_code in (400, 404)


def test_ein_geloeschtes_konto_nimmt_seine_zeilen_nicht_mit(client, konten):
    anmelden(client, "anna")
    post(client, "crm_organizations", {"name": "Acme"})
    konten[0].delete()
    org = Organization.objects.get()
    assert org.user is None
