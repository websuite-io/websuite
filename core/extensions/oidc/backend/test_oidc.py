"""Anmelden ueber einen OIDC-Anbieter - mit einem nachgebauten Anbieter statt Netz."""

import base64
import json
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as client_module
from core.backend.platform.models import OidcIdentity

ISSUER = "https://portal.example.org/openid"
OIDC = {
    "ISSUER": ISSUER,
    "CLIENT_ID": "modulstack",
    "CLIENT_SECRET": "geheim",
    "LABEL": "Mit Libre Workspace anmelden",
    "SCOPES": "openid profile email groups admin",
    "ADMIN_GROUP": "admin",
    "CA_BUNDLE": "",
}


def jwt(payload: dict) -> str:
    part = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
    return f"{part({'alg': 'RS256'})}.{part(payload)}.signatur"


class Anbieter:
    """Discovery, Token und Userinfo wie bei Libre Workspace (django-oidc-provider)."""

    def __init__(self):
        self.claims = {
            "sub": "42",
            "preferred_username": "anna",
            "email": "anna@example.org",
            "given_name": "Anna",
            "family_name": "Muster",
            "groups": ["Mitarbeiter", "admin"],
            "admin": True,
        }
        self.issuer = ISSUER
        self.aud = "modulstack"
        self.nonce = None  # aus der Anfrage, wenn None
        self.token_status = 200
        self.with_exp = True
        self.auth_time = None  # nur im ID-Token, wenn gesetzt
        self.requests = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if path.endswith("/.well-known/openid-configuration"):
            return httpx.Response(200, json={
                "issuer": self.issuer,
                "authorization_endpoint": f"{ISSUER}/authorize",
                "token_endpoint": f"{ISSUER}/token",
                "userinfo_endpoint": f"{ISSUER}/userinfo",
                "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
            })
        if path.endswith("/token"):
            if self.token_status != 200:
                return httpx.Response(self.token_status, json={"error": "invalid_grant"})
            return httpx.Response(200, json={
                "access_token": "zugang",
                "id_token": jwt({"iss": self.issuer, "aud": self.aud, "sub": self.claims["sub"], "nonce": self.nonce,
                                 **({"exp": time.time() + 300} if self.with_exp else {}),
                                 **({"auth_time": self.auth_time} if self.auth_time is not None else {})}),
            })
        if path.endswith("/userinfo"):
            assert request.headers["Authorization"] == "Bearer zugang"
            return httpx.Response(200, json=self.claims)
        return httpx.Response(404)


@pytest.fixture
def anbieter(monkeypatch, settings, db):
    cache.clear()
    settings.MODULSTACK_OIDC = dict(OIDC)
    a = Anbieter()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(a.handler))
    return a


def anmelden(client, anbieter, next="/crm"):
    """Bis zum Anbieter und zurück - gibt die letzte Antwort zurück."""
    start = client.get(f"/api/auth/oidc/login?next={next}")
    assert start.status_code == 302
    query = parse_qs(urlsplit(start["Location"]).query)
    if anbieter.nonce is None:
        anbieter.nonce = query["nonce"][0]
    return client.get(f"/api/auth/oidc/callback?code=c0de&state={query['state'][0]}"), query


def fehler(response) -> str:
    assert response.status_code == 302
    assert response["Location"].startswith("/login?")
    return parse_qs(urlsplit(response["Location"]).query)["oidc_error"][0]


def test_ohne_einrichtung_kein_knopf(client, db):
    assert client.get("/api/auth/config").json() == {"local": True, "oidc": None, "password_reset": False, "channel": "",
                                                     "portal": False, "edition": "community"}
    assert client.get("/api/auth/oidc/login").status_code == 404


def test_mit_einrichtung_ein_knopf(client, anbieter):
    body = client.get("/api/auth/config").json()
    assert body["oidc"] == {"label": "Mit Libre Workspace anmelden"}
    assert body["channel"] == ""


def test_weiterleitung_zum_anbieter_mit_pkce(client, anbieter):
    start = client.get("/api/auth/oidc/login?next=/crm")
    ziel = urlsplit(start["Location"])
    q = parse_qs(ziel.query)
    assert f"{ziel.scheme}://{ziel.netloc}{ziel.path}" == f"{ISSUER}/authorize"
    assert q["client_id"] == ["modulstack"]
    assert q["redirect_uri"] == ["http://testserver/api/auth/oidc/callback"]
    assert q["code_challenge_method"] == ["S256"]
    assert q["scope"] == ["openid profile email groups admin"]
    assert len(q["state"][0]) > 30 and len(q["nonce"][0]) > 30


def test_noch_einmal_anmelden_fragt_den_anbieter_neu(client, anbieter):
    """Erneut anmelden (`reauth`) nur fuer ein angemeldetes Konto: `prompt=login` und `max_age=0`."""
    assert "prompt=" not in client.get("/api/auth/oidc/login?reauth=true")["Location"]  # nicht angemeldet
    anbieter.auth_time = time.time()
    anmelden(client, anbieter)
    anbieter.nonce = None
    location = client.get("/api/auth/oidc/login?reauth=true")["Location"]
    assert "prompt=login" in location and "max_age=0" in location
    assert "prompt=" not in client.get("/api/auth/oidc/login")["Location"]


def test_erste_anmeldung_legt_konto_an(client, anbieter):
    antwort, _ = anmelden(client, anbieter)
    assert antwort.status_code == 302 and antwort["Location"] == "/crm"
    me = client.get("/api/auth/me").json()
    assert me["username"] == "anna" and me["is_staff"] is True
    user = get_user_model().objects.get(username="anna")
    assert not user.has_usable_password()
    assert (user.email, user.first_name, user.last_name) == ("anna@example.org", "Anna", "Muster")
    assert sorted(user.groups.values_list("name", flat=True)) == ["Mitarbeiter", "admin"]
    assert OidcIdentity.objects.get().subject == "42"


def test_code_tausch_mit_geheimnis_und_verifier(client, anbieter):
    anmelden(client, anbieter)
    token = next(r for r in anbieter.requests if r.url.path.endswith("/token"))
    body = parse_qs(token.content.decode())
    assert body["grant_type"] == ["authorization_code"] and body["code"] == ["c0de"]
    assert len(body["code_verifier"][0]) >= 43
    assert token.headers["Authorization"].startswith("Basic ")


def test_zweite_anmeldung_fuehrt_nach_und_nimmt_rechte(client, anbieter):
    anmelden(client, anbieter)
    client.post("/api/auth/logout")
    anbieter.nonce = None
    anbieter.claims.update(groups=["Mitarbeiter"], admin=False, email="neu@example.org", preferred_username="umbenannt")
    anmelden(client, anbieter)
    user = get_user_model().objects.get()
    # Über `sub` erkannt - der neue Name legt kein zweites Konto an.
    assert user.username == "anna" and user.email == "neu@example.org"
    assert user.is_staff is False
    assert list(user.groups.values_list("name", flat=True)) == ["Mitarbeiter"]


def test_gleichnamiges_lokales_konto_wird_nicht_uebernommen(client, anbieter):
    get_user_model().objects.create_user("anna", password="geheim123", is_staff=True)
    antwort, _ = anmelden(client, anbieter)
    assert "gibt es hier schon" in fehler(antwort)
    assert client.get("/api/auth/me").status_code == 401


def test_verknuepftes_lokales_konto(client, anbieter):
    lokal = get_user_model().objects.create_user("dustin", password="geheim123")
    OidcIdentity.objects.create(user=lokal, issuer=ISSUER, subject="42")
    anmelden(client, anbieter)
    assert client.get("/api/auth/me").json()["username"] == "dustin"


def test_falscher_state(client, anbieter):
    client.get("/api/auth/oidc/login")
    assert "passt nicht" in fehler(client.get("/api/auth/oidc/callback?code=x&state=gefaelscht"))


def test_callback_ohne_login_davor(client, anbieter):
    assert "passt nicht" in fehler(client.get("/api/auth/oidc/callback?code=x&state=y"))


def test_state_gilt_nur_einmal(client, anbieter):
    antwort, query = anmelden(client, anbieter)
    client.post("/api/auth/logout")
    nochmal = client.get(f"/api/auth/oidc/callback?code=c0de&state={query['state'][0]}")
    assert "passt nicht" in fehler(nochmal)


def test_falsche_nonce(client, anbieter):
    anbieter.nonce = "fremd"
    antwort, _ = anmelden(client, anbieter)
    assert "passt nicht zu dieser Anmeldung" in fehler(antwort)


def test_fremder_aussteller_im_token(client, anbieter):
    start = client.get("/api/auth/oidc/login")
    q = parse_qs(urlsplit(start["Location"]).query)
    anbieter.nonce = q["nonce"][0]
    anbieter.issuer = ISSUER  # Discovery stimmt …
    cache.set(f"oidc:discovery:{ISSUER}", None)
    orig = anbieter.handler

    def boese(request):
        response = orig(request)
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "zugang", "id_token": jwt(
                {"iss": "https://boese.example", "aud": "modulstack", "sub": "42", "nonce": anbieter.nonce})})
        return response

    client_module._transport = httpx.MockTransport(boese)
    antwort = client.get(f"/api/auth/oidc/callback?code=c&state={q['state'][0]}")
    assert "anderen Aussteller" in fehler(antwort)


def test_fremde_audience(client, anbieter):
    anbieter.aud = "nextcloud"
    antwort, _ = anmelden(client, anbieter)
    assert "nicht für diese App" in fehler(antwort)


def test_discovery_mit_falschem_namen(client, anbieter):
    anbieter.issuer = "https://anderer.example/openid"
    assert "nennt sich" in fehler(client.get("/api/auth/oidc/login"))


def test_abgelehnter_code(client, anbieter):
    anbieter.token_status = 400
    antwort, _ = anmelden(client, anbieter)
    assert "nicht angenommen" in fehler(antwort)


def test_anbieter_meldet_fehler(client, anbieter):
    client.get("/api/auth/oidc/login")
    antwort = client.get("/api/auth/oidc/callback?error=access_denied&error_description=Abgebrochen")
    assert "Abgebrochen" in fehler(antwort)


# Tab und Zeilenumbruch entfernt der Browser aus einer Adresse: aus `/\t/boese.example` wird `//boese.example`.
@pytest.mark.parametrize("ziel", ["https://boese.example", "//boese.example", "/\\boese.example", "/\t/boese.example",
                                  "/\n/boese.example", "/\r/boese.example", "/%09/boese.example", "/\x00/x",
                                  "/ /boese.example"])
def test_keine_offene_weiterleitung(client, anbieter, ziel):
    antwort, _ = anmelden(client, anbieter, next=ziel)
    assert antwort["Location"] == "/dashboard"


def test_gesperrtes_konto(client, anbieter):
    anmelden(client, anbieter)
    get_user_model().objects.filter(username="anna").update(is_active=False)
    client.post("/api/auth/logout")
    anbieter.nonce = None
    antwort, _ = anmelden(client, anbieter)
    assert "gesperrt" in fehler(antwort)


def test_geheimnis_steht_nicht_im_protokoll(client, anbieter):
    from core.backend.platform.models import OutboundCall

    anmelden(client, anbieter)
    for call in OutboundCall.objects.all():
        assert "geheim" not in f"{call.path}{call.error}" and "zugang" not in f"{call.path}{call.error}"


def test_freigabeseite_fuer_claude_bietet_den_anmeldedienst(client, anbieter):
    from core.backend.platform.models import OAuthClient

    OAuthClient.objects.create(client_id="c1", name="Claude", redirect_uris=["https://claude.ai/cb"])
    url = ("/oauth/authorize?client_id=c1&redirect_uri=https://claude.ai/cb&response_type=code"
           "&code_challenge=abc&code_challenge_method=S256&state=s")
    html = client.get(url).content.decode()
    assert "Mit Libre Workspace anmelden" in html
    assert "/api/auth/oidc/login?next=%2Foauth%2Fauthorize%3Fclient_id%3Dc1" in html


def test_id_token_ohne_ablauf_gilt_nicht(client, anbieter):
    """Ohne `exp` kein gueltiges ID-Token - vorher wurde die Pruefung dann uebersprungen (Review 21.10.2026)."""
    anbieter.with_exp = False
    antwort, _ = anmelden(client, anbieter)
    assert "abgelaufen" in fehler(antwort)



# --- Frische Anmeldung nur mit Nachweis (Review w3 vom 21.10.2026, F4) --------------------------


def _frisch(client) -> bool:
    import json as _json

    response = client.post("/api/api-keys", data=_json.dumps({"name": "x"}), content_type="application/json")
    return response.status_code == 200


def _erneut(client, anbieter, next="/settings"):
    anbieter.nonce = None
    start = client.get("/api/auth/oidc/login?" + urlencode({"reauth": "true", "next": next}))
    query = parse_qs(urlsplit(start["Location"]).query)
    anbieter.nonce = query["nonce"][0]
    return client.get(f"/api/auth/oidc/callback?code=c0de&state={query['state'][0]}")


def test_stilles_sso_ist_nicht_frisch(client, anbieter):
    anmelden(client, anbieter)  # ohne auth_time: der Anbieter hat nur seine Sitzung genutzt
    assert client.get("/api/auth/me").status_code == 200
    assert not _frisch(client)


def test_sso_mit_geprueftem_auth_time_ist_frisch(client, anbieter):
    anbieter.auth_time = time.time() - 30
    anmelden(client, anbieter)
    assert _frisch(client)


def test_alte_sso_anmeldung_ist_nicht_frisch(client, anbieter):
    anbieter.auth_time = time.time() - 3600
    anmelden(client, anbieter)
    assert not _frisch(client)


def test_erneut_anmelden_mit_nachweis(client, anbieter):
    anmelden(client, anbieter)
    assert not _frisch(client)
    anbieter.auth_time = time.time()
    antwort = _erneut(client, anbieter)
    assert antwort.status_code == 302 and antwort["Location"] == "/settings"
    assert _frisch(client)


@pytest.mark.parametrize("auth_time", [None, "jetzt", 0, "zukunft"])
def test_erneut_anmelden_ohne_gueltigen_nachweis(client, anbieter, auth_time):
    anmelden(client, anbieter)
    anbieter.auth_time = {"jetzt": str(time.time()), "zukunft": time.time() + 3600}.get(auth_time, auth_time)
    if auth_time is None:
        anbieter.auth_time = None
    antwort = _erneut(client, anbieter)
    assert "nicht bestätigt" in fehler(antwort)
    assert not _frisch(client)


def test_erneut_anmelden_mit_fremdem_konto(client, anbieter):
    anmelden(client, anbieter)
    anbieter.claims = {**anbieter.claims, "sub": "99", "preferred_username": "fremd"}
    anbieter.auth_time = time.time()
    antwort = _erneut(client, anbieter)
    assert "anderen Konto" in fehler(antwort)
    assert not _frisch(client)


# --- Erneut anmelden im Popup: zurueck auf /bestaetigt (22.10.2026) -------------------------------


def test_popup_erfolg_endet_auf_bestaetigt(client, anbieter):
    anmelden(client, anbieter)
    anbieter.auth_time = time.time()
    antwort = _erneut(client, anbieter, next="/bestaetigt")
    assert antwort.status_code == 302 and antwort["Location"] == "/bestaetigt"
    assert _frisch(client)


@pytest.mark.parametrize("fall, code", [("ohne_nachweis", "nachweis"), ("fremdes_konto", "konto")])
def test_popup_fehler_endet_auf_bestaetigt_mit_code(client, anbieter, fall, code):
    anmelden(client, anbieter)
    if fall == "fremdes_konto":
        anbieter.claims = {**anbieter.claims, "sub": "99", "preferred_username": "fremd"}
        anbieter.auth_time = time.time()
    else:
        anbieter.auth_time = None
    antwort = _erneut(client, anbieter, next="/bestaetigt?zurueck=%2Fsettings")
    assert antwort["Location"] == "/bestaetigt?zurueck=%2Fsettings&" + urlencode({"fehler": code})
    assert not _frisch(client)


def test_popup_fehler_nur_fuer_die_seite_bestaetigt(client, anbieter):
    # Ein anderes Ziel bekommt den Fehler nicht angehaengt - es geht zur Anmeldeseite wie bisher.
    anmelden(client, anbieter)
    anbieter.auth_time = None
    antwort = _erneut(client, anbieter, next="/bestaetigtX")
    assert antwort["Location"].startswith("/login?")
    # Und eine fremde Adresse als Ziel bleibt abgewiesen (safe_next).
    anbieter.auth_time = time.time()
    antwort = _erneut(client, anbieter, next="//boese.example/bestaetigt")
    assert antwort["Location"] == "/dashboard"


# --- Eine Erweiterung des Core: aus heisst aus (core.oidc) --------------------------------------


def test_aus_heisst_aus(client, anbieter, settings, tmp_path):
    """Ausgeschaltet: kein Knopf, die Wege antworten nicht, die Anmeldung mit Passwort bleibt."""
    from core.backend.registry.state import ModuleState, write_state

    settings.DATA_DIR = tmp_path
    assert client.get("/api/auth/config").json()["oidc"] is not None
    assert client.get("/api/auth/oidc/login").status_code == 302

    write_state(tmp_path, ModuleState(("crm",), frozenset({"core.oidc"})))
    assert client.get("/api/auth/config").json()["oidc"] is None
    assert client.get("/api/auth/oidc/login").status_code == 404
    assert client.get("/api/auth/oidc/callback?code=x&state=y").status_code == 404
    # Auch die Freigabeseite fuer claude.ai bietet ihn nicht mehr an (gueltige Anfrage, Seite kommt).
    from core.backend.platform.models import OAuthClient

    OAuthClient.objects.create(client_id="c1", name="Claude", redirect_uris=["https://claude.ai/cb"])
    page = client.get("/oauth/authorize?client_id=c1&redirect_uri=https://claude.ai/cb&response_type=code"
                      "&code_challenge=abc&code_challenge_method=S256&state=s")
    assert page.status_code == 200 and b"/api/auth/oidc/login" not in page.content
    # Anmelden mit Passwort geht weiter.
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.post("/api/auth/login", data=json.dumps({"username": "anna", "password": "geheim123"}),
                       content_type="application/json").status_code == 200


def test_portal_konto_nicht_im_portal_eines_anderen_unternehmens(client, anbieter, settings):
    """Dieselbe Regel wie beim Passwort (`host_allows`): ein Zugang von A meldet sich nicht im Portal von B an."""
    from django.test import Client

    from core.backend.database.companies import first_company
    from core.backend.platform.models import Company, PortalAccount

    anmelden(client, anbieter)
    anna = get_user_model().objects.get(username="anna")
    a = first_company()
    Company.objects.create(name="B", short="BB", position=1, portal_host="portal.b.example")
    PortalAccount.objects.create(user=anna, module="kundenportal", subject="x", company=a)
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "portal.b.example"]
    fremd = Client(HTTP_HOST="portal.b.example")
    anbieter.nonce = None
    antwort, _ = anmelden(fremd, anbieter)
    assert antwort.status_code == 302 and antwort["Location"].startswith("/login?")
    assert fremd.get("/api/auth/me").status_code in (401, 403)
