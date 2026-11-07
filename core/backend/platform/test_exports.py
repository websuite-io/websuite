"""Das Recht „Daten exportieren“ (`core.export`, `platform/exports.py`) - auf jedem Weg gleich."""

import json
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.platform.access import digest, find_key, new_secret
from core.backend.platform.exports import EXPORT_RIGHT, can_export, grant_export
from core.backend.platform.models import ApiKey, EventRecord
from core.backend.registry.rights import read_rights, with_entry, write_rights


@pytest.fixture
def konten(db):
    User = get_user_model()
    return {
        "chefin": User.objects.create_user("chefin", password="geheim123", is_staff=True),
        "anna": User.objects.create_user("anna", password="geheim123"),
        "bert": User.objects.create_user("bert", password="geheim123"),
    }


def anmelden(client, name):
    assert client.login(username=name, password="geheim123")
    return client


def schluessel_anlegen(client):
    return client.post("/api/api-keys", data=json.dumps({"name": "Skript"}), content_type="application/json")


WEGE = [
    ("get", "/api/account/export"),
    ("get", "/api/account/export?format=json"),
    ("get", "/api/account/export/estimate"),
]


def test_das_recht_ist_angemeldet():
    from core.backend.registry import RIGHTS

    assert RIGHTS[EXPORT_RIGHT].module == "core"


def test_ohne_recht_kein_export_auf_keinem_weg(client, konten):
    anmelden(client, "anna")
    for method, path in WEGE:
        response = getattr(client, method)(path)
        assert response.status_code == 403, path
        assert "Daten exportieren" in response.json()["detail"]
    assert schluessel_anlegen(client).status_code == 403
    assert not ApiKey.objects.exists()
    assert client.get("/api/auth/me").json()["can_export"] is False
    assert not EventRecord.objects.filter(kind="core.export").exists()


def test_admins_haben_es_immer(client, konten):
    anmelden(client, "chefin")
    assert client.get("/api/auth/me").json()["can_export"] is True
    for method, path in WEGE:
        assert getattr(client, method)(path).status_code == 200, path
    assert schluessel_anlegen(client).status_code == 200


def test_mit_recht_am_konto(client, konten, settings):
    grant_export("anna")
    anmelden(client, "anna")
    assert client.get("/api/auth/me").json()["can_export"] is True
    assert EXPORT_RIGHT in client.get("/api/auth/me").json()["rights"]
    export = client.get("/api/account/export?format=json")
    assert export.status_code == 200
    # Die Datei heisst nach dem Produkt (websuite-JJJJ-MM-TT.json), nicht nach dem Core.
    assert f'filename="{settings.PRODUCT.name}-' in export["Content-Disposition"]
    assert schluessel_anlegen(client).status_code == 200


def test_mit_recht_ueber_die_gruppe(client, konten, settings):
    vertrieb = Group.objects.create(name="Vertrieb")
    konten["bert"].groups.add(vertrieb)
    write_rights(settings.DATA_DIR, with_entry(read_rights(settings.DATA_DIR), "groups", "Vertrieb", [EXPORT_RIGHT]))
    assert can_export(konten["bert"]) and not can_export(konten["anna"])
    anmelden(client, "bert")
    assert client.get("/api/account/export").status_code == 200


def test_jeder_export_steht_im_ereignisspeicher(client, konten):
    anmelden(client, "chefin")
    client.get("/api/account/export?format=json")
    eintrag = EventRecord.objects.get(kind="core.export")
    assert eintrag.actor == konten["chefin"] and eintrag.source == "core"
    assert eintrag.properties["kind"] == "account.json"
    assert isinstance(eintrag.properties["tables"], dict) and "rows" in eintrag.properties
    # Nur Namen und Zahlen - keine Inhalte.
    assert all(isinstance(v, int) for v in eintrag.properties["tables"].values())

    schluessel_anlegen(client)
    assert EventRecord.objects.filter(kind="core.export", properties__kind="api_key").count() == 1


def test_schluessel_ruhen_ohne_recht(client, konten, settings):
    """Verliert ein Konto das Recht, gilt sein Schluessel nicht mehr - bekommt es es wieder, gilt er wieder."""
    secret = new_secret()
    ApiKey.objects.create(user=konten["anna"], name="alt", scope=ApiKey.READ, kind=ApiKey.KEY,
                          prefix=secret[:10], key_hash=digest(secret))
    assert find_key(secret) is None
    assert client.get("/api/events", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401

    grant_export("anna")
    assert find_key(secret) is not None
    assert client.get("/api/events", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 200

    # In der eigenen Liste markiert, solange es ruht.
    write_rights(settings.DATA_DIR, {"groups": {}, "users": {}})
    anmelden(client, "anna")
    assert [k["paused"] for k in client.get("/api/keys").json()["keys"]] == [True]


def test_mcp_freigabe_ohne_recht_nicht(client, konten):
    """Einen Dienst (claude.ai) verbinden ist ein Zugang wie ein Schluessel - ohne Recht kein Code."""
    import base64
    import hashlib
    import secrets

    from core.backend.platform.models import OAuthClient

    redirect = "https://claude.ai/api/mcp/auth_callback"
    oauth_client = OAuthClient.objects.create(client_id="probe", name="Probe", redirect_uris=[redirect])
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    form = {"client_id": oauth_client.client_id, "redirect_uri": redirect, "response_type": "code",
            "code_challenge": challenge, "code_challenge_method": "S256", "state": "s", "decision": "allow",
            "username": "anna", "password": "geheim123"}

    response = client.post("/oauth/authorize", form)
    assert response.status_code == 403 and "Daten exportieren" in response.content.decode()

    client.logout()
    grant_export("anna")
    response = client.post("/oauth/authorize", form)
    assert response.status_code == 302 and "code" in parse_qs(urlparse(response["Location"]).query)
    assert EventRecord.objects.filter(kind="core.export", properties__kind="mcp").count() == 1
