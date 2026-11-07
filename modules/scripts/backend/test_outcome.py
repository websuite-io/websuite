"""
Skript 0.11: die Bedeutung einer Antwort oder eines Abschnitts fuer den Anruf.

Ein freier Schluessel - dieses Modul kennt das CRM nicht. Geprueft wird, dass
er ueberall mitgeht, wo Abschnitte und Zweige hin- und hergehen: ueber die API
des Browsers, in die Sicherung und zurueck, ueber MCP und in die Demo-Daten.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export

from core.backend.platform.backup import export_tables, row_to_dict

from .backup_io import ScriptsBackup
from .models import Script, ScriptBranch, ScriptSection
from modules.scripts.public import create_demo_phone_script


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("dustin", password="geheim123")


@pytest.fixture
def tree(user):
    script = Script.objects.create(user=user, title="Kaltakquise")
    a = ScriptSection.objects.create(user=user, script=script, section_order=1, section_text="Hallo.")
    b = ScriptSection.objects.create(
        user=user, script=script, section_order=2, section_text="Bis Donnerstag.",
        title="Termin vereinbart", outcome="appointment",
    )
    branch = ScriptBranch.objects.create(
        user=user, script=script, from_section=a, to_section=b, label="Termin passt",
        outcome="appointment",
    )
    return script, a, b, branch


def test_ohne_angabe_bedeutet_nichts(user):
    script = Script.objects.create(user=user, title="Leer")
    section = ScriptSection.objects.create(user=user, script=script, section_order=1)
    branch = ScriptBranch.objects.create(
        user=user, script=script, from_section=section, to_section=section, label="weiter"
    )
    assert section.outcome == ""
    assert branch.outcome == ""


def test_die_api_liest_und_schreibt_die_bedeutung(client, user, tree):
    _, a, b, branch = tree
    assert client.login(username="dustin", password="geheim123")

    rows = client.get(f"/api/db/script_branches?id=eq.{branch.id}").json()
    assert rows[0]["outcome"] == "appointment"
    rows = client.get(f"/api/db/script_sections?id=eq.{b.id}").json()
    assert rows[0]["outcome"] == "appointment"

    client.patch(
        f"/api/db/script_branches?id=eq.{branch.id}",
        data=json.dumps({"outcome": "callback"}),
        content_type="application/json",
    )
    client.patch(
        f"/api/db/script_sections?id=eq.{a.id}",
        data=json.dumps({"outcome": "wrong_contact"}),
        content_type="application/json",
    )
    branch.refresh_from_db()
    a.refresh_from_db()
    assert branch.outcome == "callback"
    assert a.outcome == "wrong_contact"


def test_die_sicherung_nimmt_die_bedeutung_mit_und_bringt_sie_zurueck(user, tree):
    _, a, b, branch = tree
    data = {
        name: [row_to_dict(row, table) for row in queryset]
        for name, table, queryset in export_tables(user)
        if name in ("scripts", "script_sections", "script_branches")
    }
    assert {row["outcome"] for row in data["script_branches"]} == {"appointment"}

    # Weg damit und wieder einlesen.
    ScriptsBackup().clear(user)
    assert not ScriptBranch.objects.exists()
    ScriptsBackup().restore(user, data, lambda path: None, [])

    assert ScriptBranch.objects.get(id=branch.id).outcome == "appointment"
    assert ScriptSection.objects.get(id=b.id).outcome == "appointment"
    assert ScriptSection.objects.get(id=a.id).outcome == ""


def test_die_demo_hat_bedeutungen(user):
    script = create_demo_phone_script(user)
    by_label = dict(script.branches.values_list("label", "outcome"))
    assert by_label["Termin passt"] == "appointment"
    assert by_label["Klingt interessant"] == "interested"
    assert script.sections.get(title="Kein Interesse").outcome == "not_interested"


# --- MCP ---------------------------------------------------------------------


@pytest.fixture
def secret(client, user):
    grant_export("dustin")  # Schluessel nur mit dem Recht „Daten exportieren“
    client.login(username="dustin", password="geheim123")
    response = client.post("/api/api-keys", data=json.dumps({"name": "t"}), content_type="application/json")
    client.logout()
    return response.json()["secret"]


def call(client, secret, name, arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    return response.json()["result"]


def test_mcp_legt_bedeutungen_an_und_aendert_sie(client, secret):
    created = call(client, secret, "scripts_create", {
        "title": "Kaltakquise",
        "sections": [
            {"key": "hook", "text": "Hallo!"},
            {"key": "ende", "title": "Termin", "text": "Bis dann.", "outcome": "appointment"},
        ],
        "branches": [{"from": "hook", "to": "ende", "label": "Passt", "outcome": "interested"}],
    })
    assert created["isError"] is False
    script_id = created["structuredContent"]["script_id"]

    read = call(client, secret, "scripts_get", {"script_id": script_id})["structuredContent"]
    assert [s["outcome"] for s in read["sections"]] == ["", "appointment"]
    branch = read["branches"][0]
    assert branch["outcome"] == "interested"

    # Nur die Bedeutung - die Antwort bleibt, wie sie war.
    changed = call(client, secret, "scripts_update_branch", {"branch_id": branch["id"], "outcome": "won"})
    assert changed["structuredContent"]["outcome"] == "won"
    assert changed["structuredContent"]["label"] == "Passt"

    section_id = read["sections"][0]["id"]
    changed = call(client, secret, "scripts_update_section", {"section_id": section_id, "outcome": "callback"})
    assert changed["structuredContent"]["outcome"] == "callback"
