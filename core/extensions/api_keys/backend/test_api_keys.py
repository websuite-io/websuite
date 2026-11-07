"""API-Schluessel (`core.api_keys`): aus heisst aus - auch fuer schon ausgestellte Schluessel."""

import json

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export

from core.backend.platform.access import digest, find_key, new_secret
from core.backend.platform.models import ApiKey
from core.backend.registry.state import ModuleState, write_state


@pytest.fixture
def anna(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("anna", password="geheim123", is_staff=True)
    assert client.login(username="anna", password="geheim123")
    return client


def anlegen(client, name="Skript"):
    return client.post("/api/api-keys", data=json.dumps({"name": name}), content_type="application/json")


def test_anlegen_und_mit_dem_schluessel_lesen(anna, client):
    secret = anlegen(anna).json()["secret"]
    client.logout()
    assert client.get("/api/events", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 200
    # Die Schluessel selbst verwaltet nur die Sitzung - mit einem Schluessel kein weiterer.
    assert client.get("/api/keys", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    assert client.post("/api/api-keys", data="{}", content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401


def test_aus_heisst_aus(anna, client, settings):
    """Aus: kein Schluessel gilt mehr (API, MCP), anlegen 404 - sehen und widerrufen gehen weiter."""
    secret = anlegen(anna).json()["secret"]
    key_id = ApiKey.objects.get().pk
    write_state(settings.DATA_DIR, ModuleState((), frozenset({"core.api_keys"})))

    assert anlegen(anna).status_code == 404
    assert find_key(secret) is None
    assert [k["name"] for k in anna.get("/api/keys").json()["keys"]] == ["Skript"]
    assert anna.delete(f"/api/keys/{key_id}").status_code == 200

    client.logout()
    assert client.get("/api/events", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    assert client.post("/mcp", data=json.dumps(rpc), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401


def test_oauth_tokens_gehoeren_zu_mcp(db, settings, tmp_path):
    """Die Art `oauth` meldet `core.mcp` an - ist MCP aus, gilt kein Token, auch wenn Schluessel an sind."""
    settings.DATA_DIR = tmp_path
    user = get_user_model().objects.create_user("bert", password="geheim123")
    grant_export("bert")  # Zugaenge gelten nur mit dem Recht „Daten exportieren“
    secret = new_secret()
    ApiKey.objects.create(user=user, name="claude.ai", kind=ApiKey.OAUTH, prefix=secret[:10], key_hash=digest(secret))
    assert find_key(secret) is not None
    write_state(tmp_path, ModuleState((), frozenset({"core.mcp"})))
    assert find_key(secret) is None
