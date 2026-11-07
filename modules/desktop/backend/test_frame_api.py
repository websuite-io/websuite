"""Laesst sich eine fremde Seite einbetten? (Desktop 1.0) - `/api/desktop/frame`, ohne Netz (MockTransport)."""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as client_module

from . import frame_api

URL = "/api/desktop/frame"
PASSWORD = "Richtig-2026-x"


class Netz:
    """Antworten nach Methode und Adresse: `(status, kopfzeilen)`; merkt sich jeden Abruf."""

    def __init__(self):
        self.pages: dict[tuple[str, str], tuple[int, dict]] = {}
        self.calls: list[tuple[str, str]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        call = (request.method, str(request.url))
        self.calls.append(call)
        status, headers = self.pages.get(call, (404, {}))
        # Der Inhalt waere gross - gelesen werden darf er nie.
        return httpx.Response(status, headers=headers, content=b"x" * 10 if request.method == "GET" else b"")


@pytest.fixture
def netz(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    cache.clear()
    fake = Netz()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(fake))
    yield fake
    cache.clear()


@pytest.fixture
def anna(client, db):
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    client.login(username="anna", password=PASSWORD)
    return user


def pruefen(client, url, **extra):
    return client.post(URL, data=json.dumps({"url": url}), content_type="application/json", **extra)


def test_abgemeldet_kein_zugang(client, db, netz):
    assert pruefen(client, "https://seite.example/").status_code == 401
    assert netz.calls == []


def test_ohne_kopfzeile_erlaubt(client, anna, netz):
    netz.pages[("HEAD", "https://seite.example/")] = (200, {})
    assert pruefen(client, "https://seite.example/").json() == {"frameable": True}
    assert netz.calls == [("HEAD", "https://seite.example/")]


def test_x_frame_options_und_frame_ancestors(client, anna, netz):
    netz.pages[("HEAD", "https://nein.example/")] = (200, {"X-Frame-Options": "DENY"})
    netz.pages[("HEAD", "https://csp.example/")] = (200, {"Content-Security-Policy": "frame-ancestors 'none'"})
    netz.pages[("HEAD", "https://eigen.example/")] = (200, {"X-Frame-Options": "SAMEORIGIN"})
    assert pruefen(client, "https://nein.example/").json() == {"frameable": False}
    assert pruefen(client, "https://csp.example/").json() == {"frameable": False}
    assert pruefen(client, "https://eigen.example/").json() == {"frameable": False}


def test_ohne_head_nur_die_kopfzeilen_des_get(client, anna, netz):
    netz.pages[("HEAD", "https://alt.example/")] = (405, {})
    netz.pages[("GET", "https://alt.example/")] = (200, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://alt.example/").json() == {"frameable": False}
    assert netz.calls == [("HEAD", "https://alt.example/"), ("GET", "https://alt.example/")]


def test_umleitung_zaehlt_die_endadresse(client, anna, netz):
    netz.pages[("HEAD", "https://kurz.example/")] = (302, {"location": "https://lang.example/start"})
    netz.pages[("HEAD", "https://lang.example/start")] = (200, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://kurz.example/").json() == {"frameable": False}


def test_zu_viele_umleitungen_unbekannt(client, anna, netz):
    for i in range(10):
        netz.pages[("HEAD", f"https://kreis.example/{i}")] = (302, {"location": f"/{i + 1}"})
    assert pruefen(client, "https://kreis.example/0").json() == {"frameable": None}
    assert len(netz.calls) == frame_api.MAX_HOPS + 2


def test_umleitung_auf_andere_schemata_endet(client, anna, netz):
    netz.pages[("HEAD", "https://boese.example/")] = (302, {"location": "file:///etc/passwd"})
    assert pruefen(client, "https://boese.example/").json() == {"frameable": None}
    assert len(netz.calls) == 1


def test_fehlerseite_und_nicht_erreichbar_unbekannt(client, anna, netz):
    netz.pages[("HEAD", "https://kaputt.example/")] = (500, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://kaputt.example/").json() == {"frameable": None}
    assert pruefen(client, "https://gibtsnicht.example/").json() == {"frameable": None}  # 404


def test_ins_eigene_netz_ruft_der_server_nicht_ab(client, anna, netz, monkeypatch):
    monkeypatch.setattr(client_module, "_transport", None)  # echte Namensaufloesung, ohne Netz
    monkeypatch.delenv("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", raising=False)
    for url in ("http://127.0.0.1:8000/", "http://169.254.169.254/latest/meta-data/", "http://[::1]/",
                "http://10.0.0.1/"):
        cache.clear()
        body = pruefen(client, url).json()
        assert body == {"frameable": None}, url
        assert set(body) == {"frameable"}  # kein Fehlertext, der etwas ueber das Netz verriete


def test_umleitung_ins_eigene_netz_endet(client, anna, netz, monkeypatch):
    netz.pages[("HEAD", "https://sprung.example/")] = (302, {"location": "http://127.0.0.1:8000/admin"})
    checked = []

    def check_public(url):
        checked.append(url)
        if "127.0.0.1" in url:
            raise client_module.PrivateTarget("intern")
        return None

    monkeypatch.setattr(client_module, "check_public", check_public)
    assert pruefen(client, "https://sprung.example/").json() == {"frameable": None}
    assert checked == ["https://sprung.example/", "http://127.0.0.1:8000/admin"]
    assert netz.calls == [("HEAD", "https://sprung.example/")]


def test_ungueltige_adressen(client, anna, netz):
    for url in ("javascript:alert(1)", "/kpi", "ftp://seite.example/", "", None, "https://"):
        assert client.post(URL, data=json.dumps({"url": url}), content_type="application/json").status_code == 422
    assert netz.calls == []


def test_http_in_einer_app_mit_https_gleich_nein(client, anna, netz, settings):
    settings.MODULSTACK_PUBLIC_URL = "https://suite.example"
    assert pruefen(client, "http://seite.example/").json() == {"frameable": False}
    assert netz.calls == []


def test_zwischenspeicher_je_host(client, anna, netz):
    netz.pages[("HEAD", "https://seite.example/a")] = (200, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://seite.example/a").json() == {"frameable": False}
    assert pruefen(client, "https://seite.example/b").json() == {"frameable": False}
    assert len(netz.calls) == 1


def test_bremse(client, anna, netz, monkeypatch):
    monkeypatch.setattr(frame_api, "LIMIT", 1)
    netz.pages[("HEAD", "https://eins.example/")] = (200, {})
    assert pruefen(client, "https://eins.example/").status_code == 200
    assert pruefen(client, "https://zwei.example/").status_code == 429
    # Was im Zwischenspeicher liegt, zaehlt nicht und geht weiter.
    assert pruefen(client, "https://eins.example/").status_code == 200


def test_frist_bricht_ab(client, anna, netz, monkeypatch):
    monkeypatch.setattr(frame_api, "DEADLINE", 0.1)
    netz.pages[("HEAD", "https://seite.example/")] = (200, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://seite.example/").json() == {"frameable": None}
    assert netz.calls == []


def test_nie_mit_schluessel_und_nicht_in_der_demo(client, anna, netz, monkeypatch):
    from django.test import RequestFactory

    from core.backend.platform import demo_gate
    from core.backend.platform.access import ApiKeyAuth, digest, new_secret, session_only_paths
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=anna, name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    assert URL.startswith(session_only_paths())
    assert ApiKeyAuth().authenticate(RequestFactory().post(URL), secret) is None
    client.logout()
    response = pruefen(client, "https://seite.example/", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    client.login(username="anna", password=PASSWORD)
    monkeypatch.setattr(demo_gate, "demo_locked", lambda user: True)
    response = pruefen(client, "https://seite.example/")
    assert response.status_code == 403 and response.json().get("demo") is True
    assert netz.calls == []


def test_demo_instanz_geht_nicht_nach_aussen(client, anna, netz, settings):
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    assert pruefen(client, "https://seite.example/").json() == {"frameable": None}
    assert netz.calls == []


def test_csrf_noetig(db, netz):
    from django.test import Client

    get_user_model().objects.create_user("bert", password=PASSWORD)
    strict = Client(enforce_csrf_checks=True)
    strict.login(username="bert", password=PASSWORD)
    assert pruefen(strict, "https://seite.example/").status_code in (401, 403)
    assert netz.calls == []


def test_desktop_aus_heisst_aus(client, anna, netz, monkeypatch):
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: name != "desktop")
    assert pruefen(client, "https://seite.example/").status_code == 404
    assert netz.calls == []


def test_ohne_abfrage_und_anker(client, anna, netz):
    """Einmal-Schluessel in der Adresse (Anmeldelinks) gehen nicht hinaus und werden nicht verbraucht."""
    netz.pages[("HEAD", "https://login.example/magic")] = (405, {})
    netz.pages[("GET", "https://login.example/magic")] = (302, {"location": "/weiter?code=geheim2#x"})
    netz.pages[("HEAD", "https://login.example/weiter")] = (200, {"X-Frame-Options": "DENY"})
    assert pruefen(client, "https://login.example/magic?token=geheim1#anker").json() == {"frameable": False}
    assert all("geheim" not in url and "#" not in url for _, url in netz.calls), netz.calls


def test_haengender_abruf_haelt_die_anfrage_nicht(client, anna, netz, monkeypatch):
    """Die Frist von httpx gilt je Lesen - ein Dienst, der tropfenweise antwortet, haelt die Anfrage nicht fest."""
    import threading
    import time

    los = threading.Event()

    def haengt(url, own):
        los.wait(10)
        return False

    monkeypatch.setattr(frame_api, "check", haengt)
    monkeypatch.setattr(frame_api, "DEADLINE", 0.2)
    start = time.monotonic()
    try:
        assert pruefen(client, "https://tropf.example/").json() == {"frameable": None}
    finally:
        los.set()
    assert time.monotonic() - start < 3
