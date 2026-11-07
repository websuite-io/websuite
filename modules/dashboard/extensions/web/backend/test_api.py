"""Dienste, Neuigkeiten und Wetter: Rechte, SSRF, Grenzen, Zwischenspeicher, „aus heisst aus“."""

import socket

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as outbound

from . import api

PASSWORD = "ein-langes-Passwort-17"

RSS = b"""<?xml version="1.0"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
  <title>Heise</title><atom:link href="https://heise.example/rss" rel="self"/><link>https://heise.example/</link>
  <item><title>Alt</title><link>https://heise.example/alt</link><pubDate>Mon, 19 Oct 2026 08:00:00 +0000</pubDate></item>
  <item><title>Neu</title><link>javascript:alert(1)</link><pubDate>Mon, 26 Oct 2026 08:00:00 +0200</pubDate></item>
</channel></rss>"""

ATOM = b"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>Blog</title><link href="https://blog.example/"/>
  <entry><title>Mitte</title><link rel="alternate" href="/mitte"/><updated>2026-10-22T10:00:00Z</updated></entry>
</feed>"""

BOMB = b"""<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;">]>
<rss><channel><title>&lol2;</title></channel></rss>"""


@pytest.fixture(autouse=True)
def leer(monkeypatch):
    cache.clear()
    monkeypatch.setattr(api, "WORKERS", 1)
    yield
    cache.clear()


@pytest.fixture
def anmelden(client, db):
    def als(staff=False):
        get_user_model().objects.create_user("clara", password=PASSWORD, is_staff=staff)
        client.login(username="clara", password=PASSWORD)
        return client

    return als


@pytest.fixture
def netz(monkeypatch):
    """Ein nachgebautes Internet: `routes[(methode, adresse)] -> httpx.Response`; merkt sich jeden Aufruf."""
    calls = []
    routes = {}

    def handler(request: httpx.Request):
        calls.append((request.method, str(request.url)))
        answer = routes.get((request.method, str(request.url))) or routes.get(("*", str(request.url)))
        if answer is None:
            return httpx.Response(404)
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    return routes, calls


@pytest.fixture
def echtes_netz(monkeypatch):
    """Wie im Betrieb: Namen werden aufgeloest und geprueft (`check_public`), nur die Antwort ist nachgebaut."""
    seen = []
    adressen = {"intern.example": "192.168.1.5", "draussen.example": "93.184.216.34"}

    class Netz(httpx.HTTPTransport):
        def handle_request(self, request):
            seen.append(request)
            if request.headers.get("Host") == "draussen.example" and request.url.path == "/weiter":
                return httpx.Response(302, headers={"Location": "https://intern.example/feed"})
            return httpx.Response(200, content=RSS)

    monkeypatch.setattr(outbound, "_transport", Netz())
    monkeypatch.delenv("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", raising=False)
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda host, *a, **k: [(socket.AF_INET, 1, 6, "", (adressen[host], 443))])
    return seen


# --- Dienste ------------------------------------------------------------------


def test_ohne_anmeldung_nichts(client, db):
    for path in ("/api/dashboard/web/monitor", "/api/dashboard/web/rss", "/api/dashboard/web/weather?place=Berlin"):
        assert client.get(path).status_code == 401


def test_dienste_mit_status_und_antwortzeit(anmelden, netz):
    routes, calls = netz
    routes[("HEAD", "https://cloud.example/")] = httpx.Response(200)
    routes[("HEAD", "https://kaputt.example/")] = httpx.Response(503)
    routes[("HEAD", "https://kein-head.example/")] = httpx.Response(405)
    routes[("GET", "https://kein-head.example/")] = httpx.Response(200, content=b"x" * 10)
    routes[("HEAD", "https://weg.example/")] = httpx.ConnectError("weg")
    body = anmelden().get("/api/dashboard/web/monitor", {"url": [
        "https://cloud.example/", "https://kaputt.example/", "https://kein-head.example/", "https://weg.example/",
    ]}).json()
    sites = {s["url"]: s for s in body["sites"]}
    assert sites["https://cloud.example/"]["ok"] and sites["https://cloud.example/"]["ms"] >= 0
    assert not sites["https://kaputt.example/"]["ok"] and sites["https://kaputt.example/"]["status"] == 503
    assert sites["https://kein-head.example/"]["ok"]
    assert not sites["https://weg.example/"]["ok"] and "nicht erreichbar" in sites["https://weg.example/"]["error"]
    assert body["private"] is False


def test_dienste_kommen_eine_minute_aus_dem_speicher(anmelden, netz):
    routes, calls = netz
    routes[("HEAD", "https://cloud.example/")] = httpx.Response(200)
    c = anmelden()
    c.get("/api/dashboard/web/monitor", {"url": "https://cloud.example/"})
    c.get("/api/dashboard/web/monitor", {"url": "https://cloud.example/"})
    assert len(calls) == 1
    assert api.MONITOR_CACHE == 60


def test_nur_http_und_hoechstens_zwanzig(anmelden, netz):
    c = anmelden()
    body = c.get("/api/dashboard/web/monitor", {"url": ["file:///etc/passwd", "gopher://x"]}).json()
    assert all(not s["ok"] and "http" in s["error"] for s in body["sites"])
    assert netz[1] == []
    zu_viele = [f"https://s{i}.example/" for i in range(21)]
    assert c.get("/api/dashboard/web/monitor", {"url": zu_viele}).status_code == 400


def test_interne_adressen_nicht_ohne_admin(anmelden, echtes_netz):
    """SSRF: ein Konto ohne Adminrecht kommt nicht ins eigene Netz - auch nicht mit `private=true`."""
    body = anmelden(staff=False).get("/api/dashboard/web/monitor",
                                     {"url": "https://intern.example/", "private": "true"}).json()
    site = body["sites"][0]
    assert body["private"] is False and not site["ok"]
    # Kein Orakel: ohne Adminrecht verraet die Meldung nicht, dass der Name ins eigene Netz zeigt.
    assert "interne Netz" not in site["error"] and "nicht erreichbar" in site["error"]
    assert echtes_netz == []  # nichts ging hinaus


def test_interne_adressen_mit_freigabe_eines_admins(anmelden, echtes_netz):
    c = anmelden(staff=True)
    ohne = c.get("/api/dashboard/web/monitor", {"url": "https://intern.example/"}).json()["sites"][0]
    assert not ohne["ok"] and "interne Netz" in ohne["error"]
    mit = c.get("/api/dashboard/web/monitor", {"url": "https://intern.example/", "private": "true"}).json()
    assert mit["private"] is True and mit["sites"][0]["ok"]


def test_oeffentliche_ziele_gehen_an_die_gepruefte_adresse(anmelden, echtes_netz):
    anmelden().get("/api/dashboard/web/monitor", {"url": "https://draussen.example/"})
    assert echtes_netz[0].url.host == "93.184.216.34" and echtes_netz[0].headers["Host"] == "draussen.example"


# --- Neuigkeiten ----------------------------------------------------------------


def test_neuigkeiten_aus_rss_und_atom_nach_datum(anmelden, netz):
    routes, _ = netz
    routes[("GET", "https://heise.example/rss")] = httpx.Response(200, content=RSS)
    routes[("GET", "https://blog.example/atom")] = httpx.Response(200, content=ATOM)
    body = anmelden().get("/api/dashboard/web/rss", {"feed": ["https://heise.example/rss", "https://blog.example/atom"],
                                                     "limit": 2}).json()
    assert [i["title"] for i in body["items"]] == ["Neu", "Mitte"]
    neu, mitte = body["items"]
    assert neu["source"] == "Heise" and neu["link"] == "" and neu["date"] == "2026-10-26T06:00:00+00:00"
    assert mitte["link"] == "https://blog.example/mitte" and mitte["source"] == "Blog"
    assert all(f["ok"] for f in body["feeds"])


def test_feed_mit_entities_wird_nicht_gelesen(anmelden, netz):
    routes, _ = netz
    routes[("GET", "https://boese.example/rss")] = httpx.Response(200, content=BOMB)
    routes[("GET", "https://kaputt.example/rss")] = httpx.Response(200, content=b"<rss><channel><title>x</ti")
    body = anmelden().get("/api/dashboard/web/rss", {"feed": ["https://boese.example/rss", "https://kaputt.example/rss"]}).json()
    assert body["items"] == []
    for feed in body["feeds"]:
        assert not feed["ok"] and feed["error"] == "Kein lesbarer RSS- oder Atom-Feed."  # ohne Zeile, Spalte, Inhalt


def test_feed_zu_gross(anmelden, netz, monkeypatch):
    routes, _ = netz
    monkeypatch.setattr(api, "MAX_FEED_BYTES", 1000)
    routes[("GET", "https://gross.example/rss")] = httpx.Response(200, content=RSS + b" " * 5000)
    feed = anmelden().get("/api/dashboard/web/rss", {"feed": "https://gross.example/rss"}).json()["feeds"][0]
    assert not feed["ok"] and "zu viel" in feed["error"]


def test_umleitung_ins_interne_netz_wird_nicht_verfolgt(anmelden, echtes_netz):
    body = anmelden().get("/api/dashboard/web/rss", {"feed": "https://draussen.example/weiter"}).json()
    assert not body["feeds"][0]["ok"] and "interne Netz" not in body["feeds"][0]["error"]
    assert [r.headers["Host"] for r in echtes_netz] == ["draussen.example"]


def test_feeds_eine_viertelstunde_im_speicher_und_hoechstens_zehn(anmelden, netz):
    routes, calls = netz
    routes[("GET", "https://heise.example/rss")] = httpx.Response(200, content=RSS)
    c = anmelden()
    c.get("/api/dashboard/web/rss", {"feed": "https://heise.example/rss"})
    c.get("/api/dashboard/web/rss", {"feed": "https://heise.example/rss"})
    assert len(calls) == 1 and api.FEED_CACHE == 15 * 60
    assert c.get("/api/dashboard/web/rss", {"feed": [f"https://f{i}.example/" for i in range(11)]}).status_code == 400


# --- Wetter -------------------------------------------------------------------

GEO = {"results": [
    {"name": "Springfield", "latitude": 39.8, "longitude": -89.6, "country": "Vereinigte Staaten", "country_code": "US", "admin1": "Illinois"},
    {"name": "Springfield", "latitude": 52.1, "longitude": 13.4, "country": "Deutschland", "country_code": "DE", "admin1": "Brandenburg"},
]}
FORECAST = {
    "timezone": "Europe/Berlin",
    "current": {"time": "2026-10-26T14:15", "temperature_2m": 11.4, "weather_code": 3, "is_day": 1},
    "hourly": {"time": [f"2026-10-26T{h:02d}:00" for h in range(24)],
               "temperature_2m": [float(h) for h in range(24)], "weather_code": [1] * 24,
               "precipitation_probability": [10] * 24},
    "daily": {"temperature_2m_min": [6.0, 5.0], "temperature_2m_max": [13.0, 12.0], "weather_code": [3, 61]},
}


@pytest.fixture
def open_meteo(monkeypatch):
    calls = []

    def handler(request: httpx.Request):
        calls.append(request.url)
        if request.url.host == "geocoding-api.open-meteo.com":
            return httpx.Response(200, json=GEO if request.url.params["name"] == "Springfield" else {})
        if request.url.host == "api.open-meteo.com":
            return httpx.Response(200, json=FORECAST)
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    return calls


def test_wetter_heute_und_stunden(anmelden, open_meteo):
    body = anmelden().get("/api/dashboard/web/weather", {"place": "Springfield, DE"}).json()
    assert body["place"]["country"] == "Deutschland" and body["place"]["latitude"] == 52.1
    assert body["current"]["temperature"] == 11.4 and body["today"] == {"min": 6.0, "max": 13.0, "code": 3}
    assert body["hours"][0]["time"] == "2026-10-26T14:00" and len(body["hours"]) == 10
    forecast = open_meteo[-1]
    assert forecast.params["latitude"] == "52.1" and forecast.params["timezone"] == "auto"


def test_wetter_eine_viertelstunde_im_speicher(anmelden, open_meteo):
    c = anmelden()
    c.get("/api/dashboard/web/weather", {"place": "Springfield"})
    c.get("/api/dashboard/web/weather", {"place": "Springfield"})
    assert len(open_meteo) == 2 and api.WEATHER_CACHE == 15 * 60  # einmal Ort, einmal Wetter


def test_wetter_ohne_oder_mit_unbekanntem_ort(anmelden, open_meteo):
    c = anmelden()
    assert c.get("/api/dashboard/web/weather").status_code == 400
    antwort = c.get("/api/dashboard/web/weather", {"place": "Nirgendwo"})
    assert antwort.status_code == 404 and "Nirgendwo" in antwort.json()["detail"]


def test_wetter_fehler_ohne_interna(anmelden, monkeypatch):
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(lambda r: httpx.Response(500, text="Traceback /srv/x.py")))
    antwort = anmelden().get("/api/dashboard/web/weather", {"place": "Springfield"})
    assert antwort.status_code == 502
    assert "Traceback" not in antwort.json()["detail"] and "/srv" not in antwort.json()["detail"]


# --- aus heisst aus -------------------------------------------------------------


def test_abgeschaltet_antwortet_nichts_und_ruft_nichts_ab(anmelden, netz, settings):
    from core.backend.registry.state import ModuleState, write_state

    c = anmelden()
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.web"}), frozenset()))
    for path in ("/api/dashboard/web/monitor?url=https://cloud.example/", "/api/dashboard/web/rss?feed=https://x.example/",
                 "/api/dashboard/web/weather?place=Berlin"):
        antwort = c.get(path)
        assert antwort.status_code == 404 and antwort["X-Modulstack-Module-Disabled"] == "dashboard.web"
    assert netz[1] == []


def test_mehrere_dienste_nebeneinander_in_reihenfolge(anmelden, netz, monkeypatch):
    routes, _ = netz
    monkeypatch.setattr(api, "WORKERS", 4)
    urls = [f"https://s{i}.example/" for i in range(6)]
    for i, url in enumerate(urls):
        routes[("HEAD", url)] = httpx.Response(200 if i % 2 else 500)
    body = anmelden().get("/api/dashboard/web/monitor", {"url": urls}).json()
    assert [s["url"] for s in body["sites"]] == urls
    assert [s["ok"] for s in body["sites"]] == [False, True] * 3


# --- Grenzen je Konto und Abruf ---------------------------------------------------


def test_bremse_je_konto(anmelden, netz, monkeypatch):
    routes, _ = netz
    routes[("HEAD", "https://cloud.example/")] = httpx.Response(200)
    routes[("GET", "https://heise.example/rss")] = httpx.Response(200, content=RSS)
    monkeypatch.setattr(api, "RATE_LIMIT", 2)
    c = anmelden()
    for path, query in (("/api/dashboard/web/monitor", {"url": "https://cloud.example/"}),
                        ("/api/dashboard/web/rss", {"feed": "https://heise.example/rss"})):
        assert [c.get(path, query).status_code for _ in range(3)] == [200, 200, 429]


def test_mit_api_schluessel_abgewiesen(db, netz):
    from django.test import Client, RequestFactory

    from core.backend.platform.access import ApiKeyAuth, digest, new_secret
    from core.backend.platform.models import ApiKey

    chef = get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    secret = new_secret()
    ApiKey.objects.create(user=chef, name="Skript", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    for path in ("/api/dashboard/web/monitor", "/api/dashboard/web/rss"):
        assert ApiKeyAuth().authenticate(RequestFactory().get(path), secret) is None
        assert Client().get(path, {"url": "https://cloud.example/", "private": "true"},
                            HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    assert netz[1] == []


def test_gesamtfrist_ueber_den_ganzen_abruf(anmelden, monkeypatch, netz):
    """Ein Ziel, das tropfenweise schickt, haelt den Abruf nicht laenger als die Gesamtfrist fest."""
    import time

    routes, _ = netz

    def tropfen():
        for _ in range(200):
            time.sleep(0.01)
            yield b" "

    routes[("GET", "https://langsam.example/rss")] = httpx.Response(200, content=tropfen())
    monkeypatch.setattr(api, "FEED_DEADLINE", 0.2)
    started = time.monotonic()
    feed = anmelden().get("/api/dashboard/web/rss", {"feed": "https://langsam.example/rss"}).json()["feeds"][0]
    assert time.monotonic() - started < 1.5
    assert not feed["ok"] and "zu lange" in feed["error"]


def test_antworten_werden_geschlossen(anmelden, netz, monkeypatch):
    """Auch wenn der Inhalt nie gelesen wird (HEAD, Umleitung) - keine offene Verbindung bleibt."""
    from . import net

    routes, _ = netz

    def strom(data=b""):
        yield data  # als Strom - Bytes laese der nachgebaute Transport sofort ganz

    routes[("HEAD", "https://cloud.example/")] = httpx.Response(200, content=strom())
    routes[("GET", "https://um.example/rss")] = httpx.Response(302, headers={"Location": "https://heise.example/rss"},
                                                               content=strom())
    routes[("GET", "https://heise.example/rss")] = httpx.Response(200, content=strom(RSS))
    offen = []
    original = net.stream

    def merken(*args, **kwargs):
        response, chunks = original(*args, **kwargs)
        offen.append(response)
        return response, chunks

    monkeypatch.setattr(net, "stream", merken)
    c = anmelden()
    c.get("/api/dashboard/web/monitor", {"url": "https://cloud.example/"})
    c.get("/api/dashboard/web/rss", {"feed": "https://um.example/rss"})
    assert len(offen) == 3 and all(r.is_closed for r in offen)


def test_wetter_hat_eine_bremse_je_konto(anmelden, open_meteo, monkeypatch):
    """Jeder neue Ort ist ein Abruf nach außen - auch das Wetter hat die Bremse wie Dienste und Feeds."""
    monkeypatch.setattr(api, "RATE_LIMIT", 2)
    c = anmelden()
    codes = [c.get("/api/dashboard/web/weather", {"place": f"Springfield{i}"}).status_code for i in range(3)]
    assert codes[-1] == 429
    assert len(open_meteo) <= 2 * 2  # je erlaubtem Abruf höchstens Ort und Wetter
