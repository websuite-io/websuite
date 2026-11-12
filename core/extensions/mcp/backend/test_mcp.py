"""Schluessel, Bearer-Zugang, der MCP-Endpunkt und die OAuth-Anmeldung fuer claude.ai."""

import base64
import hashlib
import json
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export
from django.utils import timezone

from core.backend.platform.models import ApiKey
from core.backend.registry import MCP_TOOLS, McpTool, McpToolError


@pytest.fixture
def anna(db):
    user = get_user_model().objects.create_user("anna", password="geheim123")
    grant_export("anna")  # Schluessel und MCP nur mit dem Recht „Daten exportieren“
    return user


def _lesen(user, arguments):
    if "fehler" in arguments:
        raise McpToolError("So nicht.")
    return {"ok": True}


def _kaputt(user, arguments):
    from django.db import IntegrityError

    from core.backend.database.errors import DataRuleError

    if arguments.get("regel"):
        raise DataRuleError("Das passt nicht zur Regel.")
    if arguments.get("datenbank"):
        raise IntegrityError("UNIQUE constraint failed: geheime_tabelle.spalte")
    raise RuntimeError("/opt/modulstack/geheim/pfad.py kaputt")


#: Zwei Werkzeuge eines erfundenen Moduls - der Core wird ohne die echten geprueft.
DEMO_TOOLS = [
    McpTool("demo_kaputt", "Kaputt", "Scheitert.", {"type": "object"}, _kaputt, writes=False, module="probe"),
    McpTool("demo_read", "Lesen", "Liest.", {"type": "object"}, _lesen, writes=False, module="probe"),
    McpTool("demo_write", "Schreiben", "Schreibt.", {"type": "object"}, _lesen, writes=True, module="probe"),
]


@pytest.fixture(autouse=True)
def demo_werkzeuge(monkeypatch):
    for tool in DEMO_TOOLS:
        monkeypatch.setitem(MCP_TOOLS, tool.name, tool)


@pytest.fixture
def signed_in(client, anna):
    client.login(username="anna", password="geheim123")
    return client


def new_key(client, scope="write", name="Test"):
    response = client.post("/api/api-keys", data=json.dumps({"name": name, "scope": scope}), content_type="application/json")
    assert response.status_code == 200, response.content
    return response.json()


def rpc(client, secret, method, params=None, msg_id=1):
    body = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        body["params"] = params
    headers = {"HTTP_AUTHORIZATION": f"Bearer {secret}"} if secret else {}
    return client.post("/mcp", data=json.dumps(body), content_type="application/json", **headers)


# --- Schluessel -------------------------------------------------------------


def test_ein_schluessel_wird_einmal_gezeigt_und_nur_als_hash_gespeichert(signed_in):
    created = new_key(signed_in, name="Claude Code")
    assert created["secret"].startswith("ms_")
    stored = ApiKey.objects.get()
    assert stored.key_hash != created["secret"] and len(stored.key_hash) == 64
    listed = signed_in.get("/api/keys").json()
    assert "secret" not in listed["keys"][0]
    assert listed["mcp_url"].endswith("/mcp")


def test_mit_schluessel_geht_die_api_ohne_sitzung(signed_in, client):
    secret = new_key(signed_in)["secret"]
    signed_in.logout()
    assert client.get("/api/db/user_settings").status_code == 401
    ok = client.get("/api/db/user_settings", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert ok.status_code == 200


def test_ein_leseschluessel_darf_nicht_schreiben(signed_in, client):
    secret = new_key(signed_in, scope="read")["secret"]
    signed_in.logout()
    response = client.post(
        "/api/db/user_settings", data=json.dumps({"accent": "blau"}), content_type="application/json",
        HTTP_AUTHORIZATION=f"Bearer {secret}",
    )
    assert response.status_code == 403


def test_konto_und_schluessel_bleiben_der_sitzung_vorbehalten(signed_in, client):
    secret = new_key(signed_in)["secret"]
    signed_in.logout()
    auth = {"HTTP_AUTHORIZATION": f"Bearer {secret}"}
    assert client.get("/api/keys", **auth).status_code == 401
    assert client.post("/api/api-keys", data="{}", content_type="application/json", **auth).status_code == 401
    assert client.get("/api/account/export/estimate", **auth).status_code == 401


def test_ein_widerrufener_schluessel_gilt_nicht_mehr(signed_in, client):
    created = new_key(signed_in)
    assert signed_in.delete(f"/api/keys/{created['id']}").status_code == 200
    assert rpc(client, created["secret"], "ping").status_code == 401


# --- MCP ----------------------------------------------------------------------


def test_ohne_zugang_zeigt_mcp_den_weg_zur_anmeldung(client, db):
    response = rpc(client, None, "initialize")
    assert response.status_code == 401
    assert "resource_metadata=" in response["WWW-Authenticate"]


def test_initialize_und_werkzeuge(signed_in, settings):
    secret = new_key(signed_in)["secret"]
    init = rpc(signed_in, secret, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}).json()
    assert init["result"]["protocolVersion"] == "2025-06-18"
    assert "tools" in init["result"]["capabilities"]
    # Der Assistent nennt die App beim Namen des Produkts, nicht beim Core (docs/namen.md).
    label = settings.PRODUCT.label or settings.PRODUCT.name
    assert init["result"]["serverInfo"]["title"] == label
    assert init["result"]["instructions"].startswith(label + ":")

    note = signed_in.post("/mcp", data=json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                          content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert note.status_code == 202

    tools = rpc(signed_in, secret, "tools/list").json()["result"]["tools"]
    names = {t["name"] for t in tools}
    assert {"demo_read", "demo_write"} <= names
    assert all("inputSchema" in t for t in tools)


def test_ein_leseschluessel_sieht_keine_schreibwerkzeuge(signed_in):
    secret = new_key(signed_in, scope="read")["secret"]
    tools = rpc(signed_in, secret, "tools/list").json()["result"]["tools"]
    assert all(t["annotations"]["readOnlyHint"] for t in tools)
    refused = rpc(signed_in, secret, "tools/call", {"name": "demo_write", "arguments": {}}).json()
    assert refused["error"]["code"] == -32602


def test_ein_falsches_argument_ist_ein_fehler_fuers_modell(signed_in):
    secret = new_key(signed_in)["secret"]
    answer = rpc(signed_in, secret, "tools/call", {"name": "demo_read", "arguments": {"fehler": 1}}).json()
    assert answer["result"]["isError"] is True


def test_get_und_fremde_herkunft(signed_in):
    assert signed_in.get("/mcp").status_code == 405
    secret = new_key(signed_in)["secret"]
    response = signed_in.post("/mcp", data="{}", content_type="application/json",
                              HTTP_AUTHORIZATION=f"Bearer {secret}", HTTP_ORIGIN="https://boese.example")
    assert response.status_code == 403


# --- OAuth fuer claude.ai --------------------------------------------------------

REDIRECT = "https://claude.ai/api/mcp/auth_callback"


def pkce():
    verifier = "v" * 64
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def register(client):
    response = client.post("/oauth/register", data=json.dumps({"client_name": "Claude", "redirect_uris": [REDIRECT]}),
                           content_type="application/json")
    assert response.status_code == 201, response.content
    return response.json()["client_id"]


def authorize(client, client_id, challenge, decision="allow", **extra):
    params = {
        "response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT, "state": "xyz",
        "code_challenge": challenge, "code_challenge_method": "S256",
        "resource": "http://testserver/mcp", "decision": decision, **extra,
    }
    return client.post("/oauth/authorize", data=params)


def test_die_metadaten_zeigen_aufeinander(client, db):
    resource = client.get("/.well-known/oauth-protected-resource").json()
    assert resource["resource"] == "http://testserver/mcp"
    server = client.get("/.well-known/oauth-authorization-server").json()
    assert server["issuer"] == resource["authorization_servers"][0]
    assert server["code_challenge_methods_supported"] == ["S256"]
    assert server["registration_endpoint"].endswith("/oauth/register")


def test_registrierung_nimmt_nur_https(client, db):
    response = client.post("/oauth/register", data=json.dumps({"redirect_uris": ["http://boese.example/cb"]}),
                           content_type="application/json")
    assert response.status_code == 400


def test_der_ganze_weg_von_claude_ai(client, anna):
    client_id = register(client)
    verifier, challenge = pkce()

    page = client.get("/oauth/authorize", {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT,
                                           "code_challenge": challenge, "code_challenge_method": "S256", "state": "xyz"})
    assert page.status_code == 200 and "Zugriff freigeben" in page.content.decode()
    assert "modulstack" not in page.content.decode().lower()

    # Anmelden und freigeben in einem Formular.
    response = authorize(client, client_id, challenge, username="anna", password="geheim123")
    assert response.status_code == 302
    query = parse_qs(urlparse(response["Location"]).query)
    assert query["state"] == ["xyz"]
    code = query["code"][0]

    tokens = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                          "redirect_uri": REDIRECT, "code_verifier": verifier}).json()
    assert tokens["token_type"] == "Bearer" and tokens["scope"] == "write"

    client.logout()
    assert rpc(client, tokens["access_token"], "tools/list").status_code == 200
    # Fuer /mcp ausgestellt - nicht fuer die ganze API.
    assert client.get("/api/db/user_settings", HTTP_AUTHORIZATION=f"Bearer {tokens['access_token']}").status_code == 401

    # Der Code gilt genau einmal.
    again = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                         "redirect_uri": REDIRECT, "code_verifier": verifier})
    assert again.status_code == 400

    # Erneuern tauscht beide Geheimnisse; das alte Token gilt nicht mehr.
    renewed = client.post("/oauth/token", {"grant_type": "refresh_token", "refresh_token": tokens["refresh_token"],
                                           "client_id": client_id}).json()
    assert rpc(client, renewed["access_token"], "ping").status_code == 200
    assert rpc(client, tokens["access_token"], "ping").status_code == 401


def test_falscher_verifier_und_ablehnung(client, anna):
    client_id = register(client)
    _, challenge = pkce()
    client.login(username="anna", password="geheim123")

    denied = authorize(client, client_id, challenge, decision="deny")
    assert "error=access_denied" in denied["Location"]

    code = parse_qs(urlparse(authorize(client, client_id, challenge)["Location"]).query)["code"][0]
    bad = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                       "redirect_uri": REDIRECT, "code_verifier": "falsch" * 10})
    assert bad.status_code == 400 and bad.json()["error"] == "invalid_grant"


def test_nur_lesen_freigeben(client, anna):
    client_id = register(client)
    verifier, challenge = pkce()
    client.login(username="anna", password="geheim123")
    code = parse_qs(urlparse(authorize(client, client_id, challenge, granted_scope="read")["Location"]).query)["code"][0]
    tokens = client.post("/oauth/token", {"grant_type": "authorization_code", "code": code, "client_id": client_id,
                                          "redirect_uri": REDIRECT, "code_verifier": verifier}).json()
    assert tokens["scope"] == "read"
    tools = rpc(client, tokens["access_token"], "tools/list").json()["result"]["tools"]
    assert all(t["annotations"]["readOnlyHint"] for t in tools)


def test_ein_abgelaufenes_token_gilt_nicht(signed_in):
    secret = new_key(signed_in)["secret"]
    ApiKey.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert rpc(signed_in, secret, "ping").status_code == 401


def test_eine_fremde_ruecksprungadresse_wird_nicht_angesprungen(client, db):
    client_id = register(client)
    response = client.get("/oauth/authorize", {"response_type": "code", "client_id": client_id,
                                               "redirect_uri": "https://boese.example/cb",
                                               "code_challenge": "x", "code_challenge_method": "S256"})
    assert response.status_code == 400


def test_werkzeuge_eines_abgeschalteten_moduls_sind_weg(signed_in, settings):
    from core.backend.registry.state import ModuleState, write_state

    secret = new_key(signed_in)["secret"]
    write_state(settings.DATA_DIR, ModuleState(("probe",), frozenset({"probe"})))
    names = {t["name"] for t in rpc(signed_in, secret, "tools/list").json()["result"]["tools"]}
    assert "demo_read" not in names
    refused = rpc(signed_in, secret, "tools/call", {"name": "demo_read", "arguments": {}}).json()
    assert refused["error"]["code"] == -32602


# --- Freigabe nur mit frischer Anmeldung (Review w3 vom 21.10.2026, F3) ------------------------


def test_alte_sitzung_bekommt_keinen_code(client, anna):
    from core.backend.accounts.reauth import SESSION_KEY

    client_id = register(client)
    _, challenge = pkce()
    client.login(username="anna", password="geheim123")
    session = client.session
    session[SESSION_KEY] = 0  # Anmeldung von gestern
    session.save()

    page = client.get("/oauth/authorize", {"response_type": "code", "client_id": client_id, "redirect_uri": REDIRECT,
                                           "code_challenge": challenge, "code_challenge_method": "S256", "state": "xyz"})
    assert "zur Bestätigung noch einmal" in page.content.decode()

    ohne = authorize(client, client_id, challenge)
    assert ohne.status_code == 403 and "Location" not in ohne
    falsch = authorize(client, client_id, challenge, password="falsch")
    assert falsch.status_code == 403 and "Location" not in falsch

    richtig = authorize(client, client_id, challenge, password="geheim123")
    assert richtig.status_code == 302 and "code" in parse_qs(urlparse(richtig["Location"]).query)


def test_frische_sitzung_braucht_kein_passwort(client, anna):
    client_id = register(client)
    _, challenge = pkce()
    client.login(username="anna", password="geheim123")  # gerade angemeldet
    response = authorize(client, client_id, challenge)
    assert response.status_code == 302 and "code" in parse_qs(urlparse(response["Location"]).query)


# --- Eine Erweiterung des Core: aus heisst aus (core.mcp) --------------------------------------


def test_aus_heisst_aus(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    client.login(username="chef", password="geheim123")
    secret = new_key(client)["secret"]
    addresses = ["/.well-known/oauth-protected-resource", "/.well-known/oauth-authorization-server",
                 "/oauth/authorize"]
    assert rpc(client, secret, "tools/list").status_code == 200
    assert all(client.get(a).status_code != 404 for a in addresses)

    overview = client.get("/api/modules").json()
    assert "core.mcp" in [e["id"] for e in overview["core"]["extensions"]]
    assert "core.mcp" in client.get("/api/modules/enabled").json()["enabled"]

    response = client.post("/api/modules/core/extensions/mcp/disable", data="{}", content_type="application/json")
    assert response.status_code == 200, response.content
    assert next(e for e in response.json()["core"]["extensions"] if e["id"] == "core.mcp")["enabled"] is False
    assert "core.mcp" not in client.get("/api/modules/enabled").json()["enabled"]
    # Kein Assistent erreicht mehr etwas - auch nicht die Anmeldung fuer claude.ai.
    assert rpc(client, secret, "tools/list").status_code == 404
    assert all(client.get(a).status_code == 404 for a in addresses)
    assert client.post("/oauth/token", data={}).status_code == 404

    assert client.post("/api/modules/core/extensions/mcp/enable", data="{}",
                       content_type="application/json").status_code == 200
    assert rpc(client, secret, "tools/list").status_code == 200


def test_den_core_schaltet_man_nicht_ab(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    client.login(username="chef", password="geheim123")
    assert client.post("/api/modules/core/disable", data="{}", content_type="application/json").status_code == 409
    response = client.post("/api/modules/core/extensions/mcp/uninstall", data=json.dumps({}),
                           content_type="application/json")
    assert response.status_code == 409 and "deinstallieren nicht" in response.json()["detail"]


def test_fehler_ohne_datenbank_und_pfad(signed_in):
    """Eine Regel spricht fuer sich; Text der Datenbank oder einer Ausnahme geht nur ins Protokoll."""
    secret = new_key(signed_in)["secret"]

    def text(arguments):
        answer = rpc(signed_in, secret, "tools/call", {"name": "demo_kaputt", "arguments": arguments}).json()
        assert answer["result"]["isError"] is True
        return answer["result"]["content"][0]["text"]

    assert text({"regel": 1}) == "Das passt nicht zur Regel."
    for arguments in ({"datenbank": 1}, {}):
        said = text(arguments)
        assert "geheime_tabelle" not in said and "UNIQUE" not in said and "/opt/" not in said, said


@pytest.mark.parametrize("wer", ["dienstkonto", "portal", "ohne_export"])
def test_freigeben_meldet_nur_an_wen_auch_der_login_anmeldete(client, db, wer):
    """
    Die Freigabe ist ein zweiter Weg zur Sitzung - sie prueft wie `/api/auth/login` (Dienstkonto, Portal-Zugang) und
    meldet erst an, wenn das Konto Dienste verbinden darf. Sonst entsteht keine Sitzung.
    """
    from core.backend.platform.exports import grant_export

    passwort = "ein-langes-Passwort-17"
    if wer == "dienstkonto":
        from core.backend.accounts import service_accounts

        user = service_accounts.create("n8n")
        user.set_password(passwort)
        user.save()
    elif wer == "portal":
        from core.backend.platform.portal import create_portal_user

        user = create_portal_user(username="kunde", email="k@example.org", password=passwort, module="kundenportal",
                                  subject="org-1")
        grant_export("kunde")
    else:
        user = get_user_model().objects.create_user("ohne", password=passwort)
    client_id = register(client)
    _, challenge = pkce()
    response = authorize(client, client_id, challenge, username=user.get_username(), password=passwort)
    assert response.status_code in (401, 403) and "Location" not in response
    assert "_auth_user_id" not in client.session


def test_registrieren_hat_grenzen(client, db, monkeypatch):
    """Offen, aber begrenzt: Zahl je Adresse und Stunde, Zahl und Laenge der Ruecksprungadressen, Aufraeumen."""
    from datetime import timedelta

    from django.utils import timezone

    from core.backend.platform.models import OAuthClient

    from . import oauth

    zu_viele = {"client_name": "x", "redirect_uris": [f"https://a.example/{i}" for i in range(6)]}
    assert client.post("/oauth/register", data=json.dumps(zu_viele), content_type="application/json").status_code == 400
    zu_lang = {"client_name": "x", "redirect_uris": ["https://a.example/" + "x" * 2100]}
    assert client.post("/oauth/register", data=json.dumps(zu_lang), content_type="application/json").status_code == 400

    alt = register(client)
    benutzt = register(client)
    OAuthClient.objects.filter(client_id__in=[alt, benutzt]).update(created_at=timezone.now() - timedelta(days=2))
    _, challenge = pkce()
    from core.backend.platform.models import OAuthCode

    OAuthCode.objects.create(code_hash="h", client=OAuthClient.objects.get(client_id=benutzt),
                             user=get_user_model().objects.create_user("x"), redirect_uri=REDIRECT,
                             code_challenge=challenge, scope="read", resource="", expires_at=timezone.now())
    register(client)
    assert not OAuthClient.objects.filter(client_id=alt).exists()
    assert OAuthClient.objects.filter(client_id=benutzt).exists()

    monkeypatch.setattr(oauth, "REGISTER_PER_HOUR", 3)
    statuses = [client.post("/oauth/register", data=json.dumps({"redirect_uris": [REDIRECT]}),
                            content_type="application/json").status_code for _ in range(3)]
    assert statuses[-1] == 429
