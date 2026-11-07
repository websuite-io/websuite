"""Die MCP-Werkzeuge der Skripte: anlegen im Import-Format, lesen, nur eigene."""

import json

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export

from .models import Script, ScriptBranch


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
    return response.json()["result"]


def test_ein_verzweigtes_skript_anlegen_und_lesen(client, secret):
    created = call(client, secret, "scripts_create", {
        "title": "Kaltakquise",
        "sections": [
            {"key": "hook", "title": "Hook", "text": "Hallo {Name}!"},
            {"key": "ja", "title": "Ja", "text": "Super."},
            {"key": "nein", "title": "Nein", "text": "Verstehe."},
        ],
        "branches": [
            {"from": "hook", "to": "ja", "label": "Ja, gerne."},
            {"from": "hook", "to": "nein", "label": "Kein Interesse."},
        ],
    })
    assert created["isError"] is False
    script_id = created["structuredContent"]["script_id"]
    script = Script.objects.get(pk=script_id)
    assert script.root_section.title == "Hook"
    assert list(ScriptBranch.objects.order_by("position").values_list("label", "position")) == [
        ("Ja, gerne.", 0), ("Kein Interesse.", 1)
    ]

    read = call(client, secret, "scripts_get", {"script_id": script_id})["structuredContent"]
    assert [s["title"] for s in read["sections"]] == ["Hook", "Ja", "Nein"]
    assert len(read["branches"]) == 2
    assert call(client, secret, "scripts_list", {})["structuredContent"]["scripts"][0]["branches"] == 2


def test_ein_zweig_auf_einen_unbekannten_key_legt_nichts_an(client, secret):
    result = call(client, secret, "scripts_create", {
        "title": "Kaputt", "sections": [{"key": "a", "text": "x"}],
        "branches": [{"from": "a", "to": "gibtsnicht", "label": "Ja"}],
    })
    assert result["isError"] is True
    # Die Transaktion nimmt auch das schon angelegte Skript zurueck.
    assert not Script.objects.exists()


def test_fremde_skripte_bleiben_unsichtbar(client, secret):
    ben = get_user_model().objects.create_user("ben", password="x")
    fremd = Script.objects.create(user=ben, title="Bens")
    assert call(client, secret, "scripts_list", {})["structuredContent"]["scripts"] == []
    assert call(client, secret, "scripts_get", {"script_id": str(fremd.id)})["isError"] is True


def test_geteilte_skripte_wie_in_der_api(client, secret):
    from django.contrib.auth.models import Group

    from core.backend.platform.models import Share

    from .models import ScriptSection

    vertrieb = Group.objects.create(name="Vertrieb")
    get_user_model().objects.get(username="anna").groups.add(vertrieb)
    ben = get_user_model().objects.create_user("ben", password="x")
    geteilt = Script.objects.create(user=ben, title="Geteilt")
    ScriptSection.objects.create(user=ben, script=geteilt, section_order=1, title="Hook")
    Script.objects.create(user=ben, title="Privat")
    Share.objects.create(table="scripts", row_id=geteilt.pk, group="Vertrieb", level="read")

    listed = call(client, secret, "scripts_list", {})["structuredContent"]["scripts"]
    assert [s["title"] for s in listed] == ["Geteilt"]
    read = call(client, secret, "scripts_get", {"script_id": str(geteilt.id)})["structuredContent"]
    assert [s["title"] for s in read["sections"]] == ["Hook"]
    assert call(client, secret, "scripts_progress", {"script_id": str(geteilt.id)})["isError"] is False
    # Lesen heisst nicht schreiben: Abschnitte an ein fremdes Skript nur dessen Besitzer.
    assert call(client, secret, "scripts_add_section", {"script_id": str(geteilt.id), "text": "x"})["isError"] is True
    # Ohne Freigabe wieder unsichtbar.
    Share.objects.all().delete()
    assert call(client, secret, "scripts_list", {})["structuredContent"]["scripts"] == []
