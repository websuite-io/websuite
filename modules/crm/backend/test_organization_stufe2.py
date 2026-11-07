"""
CRM 0.7, Stufe 2: die Module sprechen von der Organisation - Merkmale an ihr (Regel, `public/`, Liste),
`organization_outcomes` nach ihrem Status, MCP-Werkzeuge fuer Organisationen. Seit CRM 0.9 ohne Leads.
"""

import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export
from django.utils import timezone

from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import ApiKey

from .models import Activity, Contact, Organization
from .rollup import org_attributes

T0 = timezone.now()


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def lead(status, attributes, minutes=0):
    return {"status": status, "attributes": attributes, "updated_at": T0 + timedelta(minutes=minutes)}


# --- Die Regel (Sicherung und Migration 0019) ----------------------------------------------------


def test_merkmale_vom_gewinner_zuerst_dann_der_juengste():
    leads = [
        lead("lead", {"kampagnen.utm_campaign": "alt", "kampagnen.utm_medium": "mail"}, minutes=1),
        lead("quali_call", {"kampagnen.utm_campaign": "herbst"}, minutes=0),
        lead("lead", {"kampagnen.utm_medium": "social", "x.y": ""}, minutes=5),
    ]
    # Abweichende Werte der anderen Leads bleiben unter `merged` (vor dem Entfernen der Leads).
    assert org_attributes(leads) == {"kampagnen.utm_campaign": "herbst", "kampagnen.utm_medium": "social",
                                     "merged": {"kampagnen.utm_campaign": ["alt"], "kampagnen.utm_medium": ["mail"]}}
    assert org_attributes([]) == {}


# --- public/ --------------------------------------------------------------------------


@pytest.fixture
def firma(db):
    org = Organization.objects.create(name="Muster GmbH", status="quali_call")
    anna = Contact.objects.create(organization=org, first_name="Anna", last_name="Muster")
    ben = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster")
    Organization.objects.filter(pk=org.pk).update(contact=anna)
    org.refresh_from_db()
    return org, anna, ben


def test_set_organization_attributes(firma):
    from modules.crm.public import set_organization_attributes

    org, a, b = firma
    assert set_organization_attributes(org.pk, "kampagnen", {"utm_campaign": "herbst", "leer": ""}) is True
    org.refresh_from_db()
    assert org.attributes == {"kampagnen.utm_campaign": "herbst"}
    assert set_organization_attributes(org.pk, "kampagnen", {"utm_campaign": None}) is True
    org.refresh_from_db()
    assert org.attributes == {}
    assert set_organization_attributes("00000000-0000-0000-0000-000000000000", "kampagnen", {"a": "b"}) is False
    assert set_organization_attributes("kaputt", "kampagnen", {"a": "b"}) is False
    with pytest.raises(ValueError):
        set_organization_attributes(org.pk, "a.b", {})
    # Ohne Chronik: das ist kein Bearbeiten durch einen Menschen.
    assert not Activity.objects.filter(kind=Activity.CHANGE).exists()


def test_set_organization_attributes_laesst_merged_stehen(firma):
    """Abweichende Werte frueherer Leads (`merged`) bleiben, was ein Modul auch setzt."""
    from modules.crm.public import set_organization_attributes

    org, a, b = firma
    Organization.objects.filter(pk=org.pk).update(
        attributes={"kampagnen.utm_campaign": "herbst", "merged": {"kampagnen.utm_campaign": ["winter"]}})
    set_organization_attributes(org.pk, "kampagnen", {"utm_campaign": "fruehling", "utm_term": "crm"})
    org.refresh_from_db()
    assert org.attributes == {"kampagnen.utm_campaign": "fruehling", "kampagnen.utm_term": "crm",
                              "merged": {"kampagnen.utm_campaign": ["winter"]}}


def test_organization_outcomes_nach_dem_status_der_organisation(firma):
    from modules.crm.public import organization_outcomes, set_organization_status

    org, a, b = firma
    andere = Organization.objects.create(name="Andere")
    out = organization_outcomes([org.pk, andere.pk, "00000000-0000-0000-0000-000000000000", None])
    assert set(out) == {str(org.pk), str(andere.pk)}
    assert out[str(org.pk)] == {"status": "quali_call", "appointment": False, "customer": False}
    set_organization_status(org.pk, "kunde")
    assert organization_outcomes([org.pk])[str(org.pk)]["customer"] is True
    # Ein Termin an der Organisation zaehlt.
    Activity.objects.create(organization=org, kind=Activity.CALL, appointment=True)
    assert organization_outcomes([org.pk])[str(org.pk)]["appointment"] is True
    assert organization_outcomes([andere.pk])[str(andere.pk)]["appointment"] is False
    assert organization_outcomes([]) == {} and organization_outcomes(["kaputt"]) == {}


# --- Tabelle crm_organizations -------------------------------------------------------


@pytest.fixture
def anna(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


def test_merkmale_lesbar_filterbar_aber_nicht_schreibbar(anna, firma):
    org, a, b = firma
    Organization.objects.filter(pk=org.pk).update(attributes={"kampagnen.utm_campaign": "herbst"})
    Organization.objects.create(name="Andere", attributes={"kampagnen.utm_campaign": "winter"})

    rows = anna.get("/api/db/crm_organizations?attributes.kampagnen.utm_campaign=ilike.herb").json()
    assert [r["name"] for r in rows] == ["Muster GmbH"]
    assert rows[0]["attributes"] == {"kampagnen.utm_campaign": "herbst"}
    rows = anna.get("/api/db/crm_organizations?order=attributes.kampagnen.utm_campaign.desc").json()
    assert [r["name"] for r in rows] == ["Andere", "Muster GmbH"]
    assert anna.get("/api/db/crm_organizations?attributes.a__b=eq.x").status_code == 400

    anna.patch(f"/api/db/crm_organizations?id=eq.{org.pk}", data=json.dumps({"attributes": {"x": "y"}}),
               content_type="application/json")
    org.refresh_from_db()
    assert org.attributes == {"kampagnen.utm_campaign": "herbst"}


def test_sicherung_nimmt_die_merkmale_mit(firma):
    org, a, b = firma
    # Ein Administrator - ohne Adminrecht fallen die Merkmale weg (nur lesbar, `backup.restorable`).
    user = get_user_model().objects.create_user("bert", is_staff=True)
    Organization.objects.filter(pk=org.pk).update(attributes={"kampagnen.utm_campaign": "herbst"})
    data = {name: [row_to_dict(row, table) for row in qs] for name, table, qs in export_tables(user)}
    data["crm_organizations"][0]["attributes"]["boese"] = {"verschachtelt": 1}
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)

    restore_atomically(user, data, lambda path: None)
    attributes = Organization.objects.get().attributes
    assert attributes == {"kampagnen.utm_campaign": "herbst"}  # nur Text, nichts Verschachteltes


# --- MCP ------------------------------------------------------------------------------


@pytest.fixture
def secret(client, db):
    get_user_model().objects.create_user("chef", password="geheim123")
    grant_export("chef")  # Schluessel nur mit dem Recht „Daten exportieren“
    client.login(username="chef", password="geheim123")
    response = client.post("/api/api-keys", data=json.dumps({"name": "t"}), content_type="application/json")
    client.logout()
    return response.json()["secret"]


def call(client, secret, name, arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    return response.json()


def test_mcp_organisation_aendern(client, secret, firma):
    org, a, b = firma
    out = call(client, secret, "crm_update_organization", {
        "organization_id": str(org.pk), "status": "kunde", "source": "Messe", "assigned_to": "chef",
        "contact_id": str(b.pk),
    })["result"]
    assert out["isError"] is False, out
    data = out["structuredContent"]
    assert (data["status"], data["source"], data["assigned_to"], data["contact"]["name"]) == \
        ("kunde", "Messe", "chef", "Ben Muster")
    # Wie ueber /api/db: die Chronik schreibt den Wechsel - mit dem Konto.
    change = Activity.objects.get(kind=Activity.STATUS_CHANGE)
    assert change.user.get_username() == "chef"


@pytest.mark.parametrize("arguments, word", [
    ({"status": "erfunden"}, "Erlaubt"),
    ({"assigned_to": "niemand"}, "niemand"),
    ({"contact_id": "fremd"}, "gibt es nicht"),
])
def test_mcp_organisation_falsche_eingaben(client, secret, firma, arguments, word):
    org, a, b = firma
    if arguments.get("contact_id") == "fremd":
        other = Organization.objects.create(name="Fremd")
        arguments = {"contact_id": str(Contact.objects.create(organization=other, last_name="F").pk)}
    out = call(client, secret, "crm_update_organization", {"organization_id": str(org.pk), **arguments})["result"]
    assert out["isError"] is True and word in out["content"][0]["text"]
    org.refresh_from_db()
    assert (org.status, org.contact_id, org.assigned_to_id) == ("quali_call", a.pk, None)


def test_mcp_organisationen_auflisten(client, secret, firma):
    org, a, b = firma
    Organization.objects.create(name="Kunde AG", status="kunde")
    Organization.objects.create(name="Lead KG")
    found = call(client, secret, "crm_list_organizations", {"status": ["kunde", "quali_call"]})["result"]
    assert sorted(o["name"] for o in found["structuredContent"]["organizations"]) == ["Kunde AG", "Muster GmbH"]
    found = call(client, secret, "crm_list_organizations", {"status": "kunde"})["result"]
    assert [o["name"] for o in found["structuredContent"]["organizations"]] == ["Kunde AG"]
    assert call(client, secret, "crm_list_organizations", {"status": ["nix"]})["result"]["isError"] is True


def test_mcp_nur_lesen_sieht_das_aendern_nicht(client, secret, firma):
    org, a, b = firma
    ApiKey.objects.update(scope=ApiKey.READ)
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    names = {t["name"] for t in response.json()["result"]["tools"]}
    assert "crm_list_organizations" in names and "crm_update_organization" not in names
    out = call(client, secret, "crm_update_organization", {"organization_id": str(org.pk), "status": "kunde"})
    assert "error" in out or out.get("result", {}).get("isError") is True
    org.refresh_from_db()
    assert org.status == "quali_call"


def test_mcp_ohne_lead_werkzeuge():
    from .mcp_tools import TOOLS

    tools = {t.name: t for t in TOOLS}
    assert not set(tools) & {"crm_list_leads", "crm_get_lead", "crm_create_lead", "crm_update_lead"}
    assert tools["crm_update_organization"].writes and not tools["crm_list_organizations"].writes
