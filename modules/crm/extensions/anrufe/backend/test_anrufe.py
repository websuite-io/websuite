"""Anrufe und Anrufarten (`crm.anrufe`) - und dass ohne die Erweiterung nichts davon antwortet."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Activity, CallType, Contact, Organization


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def mitarbeiter(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def org(db):
    """Seit CRM 0.9 ohne Lead: der Status steht an der Organisation, die Person ist ihr Ansprechpartner."""
    org = Organization.objects.create(name="Beispiel GmbH", status="lead")
    org.contact = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster")
    org.save()
    return org


def test_es_gibt_die_drei_typen(db):
    assert list(CallType.objects.values_list("name", flat=True)) == ["Kaltakquise", "Setter Call", "Closing Call"]


def test_termin_im_skript_setzt_den_status(mitarbeiter, org):
    kalt = CallType.objects.get(name="Kaltakquise")
    data = post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "call_type_id": str(kalt.id), "reached": True,
        "outcomes": ["interested", "appointment"], "duration_seconds": 95, "notes": "Dienstag 10 Uhr",
    }).json()
    assert data["status_to"] == "quali_call" and data["appointment"] is True
    call = Activity.objects.get(kind="call")
    assert (call.call_type_name, call.outcomes, call.duration_seconds) == ("Kaltakquise", ["interested", "appointment"], 95)
    org.refresh_from_db()
    assert org.status == "quali_call" and org.last_contacted_at is not None
    assert call.contact_id == org.contact_id  # ohne Angabe: der Ansprechpartner
    assert Activity.objects.filter(kind="status_change", organization=org).exists()


def test_derselbe_termin_im_setter_call_ist_der_naechste_schritt(mitarbeiter, org):
    setter = CallType.objects.get(name="Setter Call")
    data = post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "call_type_id": str(setter.id), "reached": True, "outcomes": ["appointment"],
    }).json()
    assert data["status_to"] == "closing_call"


def test_nicht_erreicht_aendert_den_status_nicht(mitarbeiter, org):
    data = post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "reached": False, "not_reached_reason": "voicemail", "outcomes": ["won"],
    }).json()
    assert data["status_to"] == "lead"
    call = Activity.objects.get(kind="call")
    assert (call.reached, call.not_reached_reason, call.outcomes) == (False, "voicemail", [])
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {"organization_id": str(org.id), "reached": False, "not_reached_reason": "x"}).status_code == 400


def test_status_von_hand_geht_vor(mitarbeiter, org):
    kalt = CallType.objects.get(name="Kaltakquise")
    data = post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "call_type_id": str(kalt.id), "reached": True, "outcomes": ["appointment"], "status": "doppelt",
    }).json()
    assert data["status_to"] == "doppelt"


def test_anruf_bei_einer_bestimmten_person(mitarbeiter, org):
    """Mit `contact_id` gilt die Person - aber nur eine dieser Organisation."""
    cem = Contact.objects.create(organization=org, first_name="Cem")
    kalt = CallType.objects.get(name="Kaltakquise")
    data = post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "contact_id": str(cem.id), "call_type_id": str(kalt.id),
        "reached": True, "outcomes": ["appointment"],
    }).json()
    assert (data["status_from"], data["status_to"]) == ("lead", "quali_call")
    call = Activity.objects.get(kind="call")
    assert (call.organization_id, call.contact_id) == (org.id, cem.id)

    fremd = Contact.objects.create(organization=Organization.objects.create(name="Andere AG"), first_name="Dora")
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "contact_id": str(fremd.id), "reached": False,
        "not_reached_reason": "voicemail"}).status_code == 404
    assert Activity.objects.filter(kind="call").count() == 1


def test_anruf_braucht_die_organisation(mitarbeiter, org):
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {"reached": False}).status_code == 400
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": "00000000-0000-0000-0000-000000000000", "reached": False}).status_code == 404
    # Seit CRM 0.9 gibt es keinen Lead mehr: `lead_id` allein reicht nicht.
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {
        "lead_id": str(org.id), "reached": False, "not_reached_reason": "voicemail"}).status_code == 400
    kalt = CallType.objects.get(name="Kaltakquise")
    post(mitarbeiter, "/api/crm/anrufe/calls", {
        "organization_id": str(org.id), "call_type_id": str(kalt.id), "reached": True, "outcomes": ["won"],
    })
    org.refresh_from_db()
    assert org.status == "kunde"


def test_typen_pflegen_nur_admins(mitarbeiter):
    assert post(mitarbeiter, "/api/crm/anrufe/call-types", {"name": "Nachfassen"}).status_code == 403


def test_typ_anlegen_und_zuordnen(admin):
    created = post(admin, "/api/crm/anrufe/call-types", {"name": "Nachfassen"}).json()
    assert created["position"] == 3
    response = admin.put(f"/api/crm/anrufe/call-types/{created['id']}", data=json.dumps({"outcome_status": {"won": "gibtsnicht"}}),
                         content_type="application/json")
    assert response.status_code == 400
    response = admin.put(f"/api/crm/anrufe/call-types/{created['id']}", data=json.dumps({"outcome_status": {"won": "kunde"}}),
                         content_type="application/json")
    assert response.json()["outcome_status"] == {"won": "kunde"}


def test_aus_heisst_aus(mitarbeiter, org, settings):
    """Ohne die Erweiterung: keine Anrufe, keine Anrufarten - die Daten bleiben im CRM."""
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.anrufe"})))
    assert post(mitarbeiter, "/api/crm/anrufe/calls", {"organization_id": str(org.id), "reached": False}).status_code == 404
    assert mitarbeiter.get("/api/db/crm_call_types").status_code in (403, 404)
    assert not Activity.objects.filter(kind="call").exists()
    assert CallType.objects.count() == 3


# --- Sicherung der Anrufarten ------------------------------------------------------------------------


def sicherung(user) -> dict:
    """Was die Sicherung eines Kontos schreibt - einmal durch JSON, wie in der Datei."""
    from core.backend.platform.backup import export_tables, row_to_dict

    data = {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in export_tables(user)}
    return json.loads(json.dumps(data))


def test_anrufarten_im_rundlauf(db):
    from core.backend.platform.backup import restore_atomically

    chef = get_user_model().objects.create_user("chef", is_staff=True)
    eigene = CallType.objects.create(name="Nachfassen", position=7, outcome_status={"won": "kunde", "appointment": "quali_call"})
    data = sicherung(chef)
    assert {row["name"] for row in data["crm_call_types"]} == {"Kaltakquise", "Setter Call", "Closing Call", "Nachfassen"}
    vorgabe = {row["name"]: row["outcome_status"] for row in data["crm_call_types"]}
    CallType.objects.all().delete()
    CallType.objects.create(name="Kaltakquise")  # eine frische Installation hat die Vorgabe mit eigener Kennung

    written = restore_atomically(chef, data, lambda path: None)

    assert written["Anrufarten"] == 3  # „Kaltakquise“ gibt es schon - kein zweites Mal
    assert sorted(CallType.objects.values_list("name", flat=True)) == ["Closing Call", "Kaltakquise", "Nachfassen", "Setter Call"]
    zurueck = CallType.objects.get(pk=eigene.pk)
    assert (zurueck.position, zurueck.outcome_status) == (7, {"won": "kunde", "appointment": "quali_call"})
    assert CallType.objects.get(name="Setter Call").outcome_status == vorgabe["Setter Call"]
    # Ein zweites Einspielen aendert nichts.
    assert restore_atomically(chef, data, lambda path: None)["Anrufarten"] == 0


def test_anrufarten_einspielen_prueft_wie_die_einstellungen(db):
    import uuid

    from core.backend.platform.backup import restore_atomically

    chef = get_user_model().objects.create_user("chef", is_staff=True)
    anna = get_user_model().objects.create_user("anna")
    row = {"id": str(uuid.uuid4()), "name": "  Rückruf  ", "position": -4,
           "outcome_status": {"won": "kunde", "lost": "gibtsnicht", "x": 5}}
    # Ohne Adminrecht nicht - die Tabelle ist nur lesbar wie in `/api/db`.
    assert restore_atomically(anna, {"crm_call_types": [row]}, lambda path: None)["Nur lesbar, nicht eingespielt"] == 1
    assert not CallType.objects.filter(pk=row["id"]).exists()
    restore_atomically(chef, {"crm_call_types": [row, {"id": "", "name": "ohne Kennung"}, "kaputt"]}, lambda path: None)
    neu = CallType.objects.get(pk=row["id"])
    assert (neu.name, neu.position, neu.outcome_status) == ("Rückruf", 0, {"won": "kunde"})
    assert not CallType.objects.filter(name="ohne Kennung").exists()


def test_abgeschaltet_ohne_anrufarten_in_der_sicherung(settings, db):
    chef = get_user_model().objects.create_user("chef", is_staff=True)
    assert "crm_call_types" in sicherung(chef)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.anrufe"})))
    data = sicherung(chef)
    assert "crm_call_types" not in data and "crm_organizations" in data
