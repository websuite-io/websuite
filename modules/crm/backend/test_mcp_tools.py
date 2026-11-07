"""Die MCP-Werkzeuge des CRM: anlegen, suchen, Chronik mit dem richtigen Autor."""

import json

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export

from .models import Activity, Organization


@pytest.fixture
def secret(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    grant_export("anna")  # Schluessel nur mit dem Recht „Daten exportieren“
    client.login(username="anna", password="geheim123")
    response = client.post("/api/api-keys", data=json.dumps({"name": "t"}), content_type="application/json")
    client.logout()
    return response.json()["secret"]


def call(client, secret, name, arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    result = response.json()["result"]
    return result


def test_organisation_anruf_und_status(client, secret):
    org = call(client, secret, "crm_create_organization", {
        "name": "Acme Coaching", "city": "Köln", "phone_country": "+49", "phone_area": "221", "phone_number": "123456",
    })["structuredContent"]
    assert org["display_id"].startswith("O")
    assert org["phone"] == "+49 221 123456"

    updated = call(client, secret, "crm_update_organization", {
        "organization_id": org["id"], "assigned_to": "anna", "source": "Facebook Ads",
    })["structuredContent"]
    assert updated["assigned_to"] == "anna"

    call(client, secret, "crm_log_activity", {
        "kind": "call", "organization_id": org["id"], "summary": "Erstgespräch", "reached": True,
        "appointment": True,
    })
    assert Organization.objects.get().last_contacted_at is not None

    call(client, secret, "crm_update_organization", {"organization_id": org["id"], "status": "quali_call"})
    change = Activity.objects.get(kind=Activity.STATUS_CHANGE)
    # Die Chronik nennt das Konto, dem der Schluessel gehoert.
    assert change.user.get_username() == "anna"

    found = call(client, secret, "crm_search", {"query": "acme"})["structuredContent"]
    assert [o["name"] for o in found["organizations"]] == ["Acme Coaching"]
    assert "leads" not in found
    detail = call(client, secret, "crm_get_organization", {"organization_id": org["id"]})["structuredContent"]
    assert {a["kind"] for a in detail["activities"]} >= {"call", "status_change"}
    assert "leads" not in detail


def test_die_lead_werkzeuge_gibt_es_nicht_mehr(client, secret):
    """Seit CRM 0.9: kein `crm_create_lead` & Co.; eine Notiz ohne Organisation geht nicht."""
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert "crm_create_organization" in names
    assert not names & {"crm_list_leads", "crm_get_lead", "crm_create_lead", "crm_update_lead"}
    result = call(client, secret, "crm_log_activity", {"kind": "note", "lead_id": "x", "summary": "?"})
    assert result["isError"] is True


def test_ein_falscher_status_ist_ein_fehler_fuers_modell(client, secret):
    org = call(client, secret, "crm_create_organization", {"name": "X"})["structuredContent"]
    result = call(client, secret, "crm_update_organization", {"organization_id": org["id"], "status": "gibtsnicht"})
    assert result["isError"] is True
    assert "Erlaubt" in result["content"][0]["text"]


def test_eine_falsche_telefonnummer_wird_abgelehnt(client, secret):
    result = call(client, secret, "crm_create_organization", {
        "name": "Y", "phone_country": "+49", "phone_area": "0221", "phone_number": "1",
    })
    assert result["isError"] is True


def test_datenbankfehler_ohne_den_text_der_datenbank():
    """Wie `/api/db`: die Meldung einer Regel geht hinaus, der Text der Datenbank nicht."""
    from django.db import IntegrityError

    from core.backend.database.errors import DataRuleError
    from core.backend.registry import McpToolError

    from .mcp_tools import saved

    class Zeile:
        def __init__(self, error):
            self.error = error

        def save(self):
            raise self.error

    with pytest.raises(McpToolError) as error:
        saved(Zeile(IntegrityError("UNIQUE constraint failed: crm_organization.number")))
    assert "crm_organization" not in str(error.value) and "UNIQUE" not in str(error.value)
    with pytest.raises(McpToolError) as error:
        saved(Zeile(DataRuleError("Der Ansprechpartner gehört zu einer anderen Organisation.")))
    assert str(error.value) == "Der Ansprechpartner gehört zu einer anderen Organisation."
