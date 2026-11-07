"""Links: eigene und fuer alle, Pruefung aufs Fenster, Favicon (docs/roadmap/v1-3-1/links.md)."""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module

from . import link_probe
from .models import LinkedApp

PASSWORD = "geheim123"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40


class Netz:
    """Seiten nach Adresse: `(status, kopfzeilen, inhalt)`."""

    def __init__(self):
        self.pages = {}
        self.calls = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.calls.append(url)
        status, headers, content = self.pages.get(url, (404, {}, b""))
        return httpx.Response(status, headers=headers, content=content)


@pytest.fixture
def netz(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    fake = Netz()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(fake))
    return fake


def anmelden(client, name="anna", staff=False):
    get_user_model().objects.create_user(name, password=PASSWORD, is_staff=staff)
    client.login(username=name, password=PASSWORD)
    return client


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


HTML = {"content-type": "text/html; charset=utf-8"}


# --- Die Pruefung -------------------------------------------------------------------------


def verdict(headers: dict, own="https://suite.example", page="https://seite.example"):
    return link_probe.frame_verdict(httpx.Headers(headers), own, page)


def test_ohne_kopfzeile_erlaubt():
    assert verdict({}) == (True, "")


def test_x_frame_options():
    assert verdict({"X-Frame-Options": "DENY"})[0] is False
    assert verdict({"X-Frame-Options": "sameorigin"})[0] is False
    assert verdict({"X-Frame-Options": "SAMEORIGIN"}, page="https://suite.example")[0] is True
    assert verdict({"X-Frame-Options": "ALLOW-FROM https://suite.example"})[0] is True  # ignorieren Browser


def test_frame_ancestors_geht_vor():
    assert verdict({"Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'"})[0] is False
    assert verdict({"Content-Security-Policy": "frame-ancestors https://suite.example",
                    "X-Frame-Options": "DENY"})[0] is True
    assert verdict({"Content-Security-Policy": "frame-ancestors *.example"})[0] is True
    assert verdict({"Content-Security-Policy": "frame-ancestors https://*.example"})[0] is True
    assert verdict({"Content-Security-Policy": "frame-ancestors https://andere.org"})[0] is False
    assert verdict({"Content-Security-Policy": "frame-ancestors 'self'"})[0] is False
    assert verdict({"Content-Security-Policy": "frame-ancestors https:"})[0] is True
    assert verdict({"Content-Security-Policy": "script-src 'self'"})[0] is True  # ohne frame-ancestors


def test_nur_der_erste_titel_zaehlt(netz):
    netz.pages["https://wiki.example/"] = (200, HTML, b"<title>Wikipedia</title><svg><title>Logo</title></svg>")
    assert link_probe.probe("https://wiki.example/", "https://suite.example", with_icon=False).title == "Wikipedia"


def test_umleitung_zaehlt_die_endadresse(netz):
    netz.pages["https://kurz.example/"] = (302, {"location": "https://lang.example/start"}, b"")
    netz.pages["https://lang.example/start"] = (200, {**HTML, "X-Frame-Options": "DENY"}, b"<title>Lang</title>")
    result = link_probe.probe("https://kurz.example/", "https://suite.example", with_icon=False)
    assert result.frameable is False and "DENY" in result.detail and result.title == "Lang"


def test_interne_adressen_ruft_der_server_nicht_ab(netz, monkeypatch):
    monkeypatch.setattr(client_module, "_transport", None)  # echte Namensaufloesung, ohne Netz
    monkeypatch.delenv("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", raising=False)
    result = link_probe.probe("http://127.0.0.1:8000/", "https://suite.example")
    assert result.reachable is False and result.frameable is None and "intern" in result.detail


def test_favicon_aus_dem_kopf_und_ohne_svg(netz):
    netz.pages["https://seite.example/"] = (200, HTML, b'<head><link rel="icon" href="/logo.svg">'
                                                     b'<link rel="shortcut icon" sizes="32x32" href="/i.png"></head>')
    netz.pages["https://seite.example/i.png"] = (200, {"content-type": "image/png"}, PNG)
    result = link_probe.probe("https://seite.example/", "https://suite.example")
    assert result.icon == PNG and result.icon_mime == "image/png"
    assert "https://seite.example/logo.svg" not in netz.calls  # SVG kann Skript enthalten


def test_sonst_favicon_ico_und_nur_echte_bilder(netz):
    netz.pages["https://seite.example/"] = (200, HTML, b"<title>x</title>")
    netz.pages["https://seite.example/favicon.ico"] = (200, {}, b"<html>kein Bild</html>")
    assert link_probe.probe("https://seite.example/", "https://suite.example").icon is None
    netz.pages["https://seite.example/favicon.ico"] = (200, {}, b"\x00\x00\x01\x00" + b"\x00" * 20)
    assert link_probe.probe("https://seite.example/", "https://suite.example").icon_ext == "ico"


# --- Die API -----------------------------------------------------------------------------


def test_jedes_konto_legt_eigene_links_an(client, db, netz):
    netz.pages["https://notizen.example/"] = (200, HTML, b"<title>Meine Notizen</title>")
    anmelden(client)
    response = post(client, "/api/apps/links", {"url": "https://notizen.example/"})
    assert response.status_code == 200, response.content
    [link] = response.json()["apps"]
    assert link["label"] == "Meine Notizen"  # ohne Namen: der Titel der Seite
    assert link["shared"] is False and link["can_edit"] is True and link["in_window"] is True
    assert response.json()["created"] == link["id"]
    # Fuer alle darf es nicht anlegen.
    assert post(client, "/api/apps/links", {"url": "https://x.example/", "shared": True}).status_code == 403


def test_eigene_links_sieht_nur_ihr_konto(client, db, netz):
    anmelden(client, "anna")
    mine = LinkedApp.objects.create(owner=get_user_model().objects.get(username="anna"), label="Annas",
                                    url="https://a.example")
    shared = LinkedApp.objects.create(label="Für alle", url="https://b.example")
    other = get_user_model().objects.create_user("bernd", password=PASSWORD)
    theirs = LinkedApp.objects.create(owner=other, label="Bernds", url="https://c.example")

    labels = {a["label"]: a["can_edit"] for a in client.get("/api/apps").json()["apps"]}
    assert labels == {"Annas": True, "Für alle": False}
    assert client.delete(f"/api/apps/links/{theirs.id.hex}").status_code == 404
    assert client.get(f"/api/apps/links/{theirs.id.hex}/favicon").status_code == 404
    assert client.delete(f"/api/apps/links/{shared.id.hex}").status_code == 403
    assert client.delete(f"/api/apps/links/{mine.id.hex}").status_code == 200


def test_admin_legt_links_fuer_alle_an(client, db, netz):
    anmelden(client, "chef", staff=True)
    response = post(client, "/api/apps/links", {"label": "Wiki", "url": "https://wiki.example/", "shared": True})
    assert response.json()["apps"][0]["shared"] is True
    link = LinkedApp.objects.get()
    assert link.owner is None
    client.logout()
    anmelden(client, "anna")
    [seen] = client.get("/api/apps").json()["apps"]
    assert seen["label"] == "Wiki" and seen["can_edit"] is False


def test_verbotener_rahmen_schaltet_das_fenster_aus(client, db, netz):
    netz.pages["https://bank.example/"] = (200, {**HTML, "Content-Security-Policy": "frame-ancestors 'none'"}, b"")
    anmelden(client)
    check = post(client, "/api/apps/links/check", {"url": "https://bank.example/"}).json()
    assert check["frameable"] is False and "verbietet" in check["detail"]
    [link] = post(client, "/api/apps/links", {"label": "Bank", "url": "https://bank.example/",
                                             "in_window": True}).json()["apps"]
    assert link["in_window"] is False and link["frameable"] is False
    # Von Hand wieder einschalten geht - manche Seiten verbieten es nur auf der Anmeldeseite.
    link_id = link["id"].split(".", 1)[1]
    [link] = client.put(f"/api/apps/links/{link_id}", data=json.dumps({"in_window": True}),
                        content_type="application/json").json()["apps"]
    assert link["in_window"] is True


def test_favicon_wird_gespeichert_und_als_bild_ausgeliefert(client, db, netz, settings):
    netz.pages["https://seite.example/"] = (200, HTML, b"<title>Seite</title>")
    netz.pages["https://seite.example/favicon.ico"] = (200, {}, PNG)
    anmelden(client)
    [link] = post(client, "/api/apps/links", {"url": "https://seite.example/"}).json()["apps"]
    assert link["image"].startswith(f"/api/apps/links/{link['id'].split('.', 1)[1]}/favicon")
    response = client.get(link["image"])
    assert response.status_code == 200 and response["Content-Type"] == "image/png"
    assert response["X-Content-Type-Options"] == "nosniff" and "sandbox" in response["Content-Security-Policy"]
    assert b"".join(response.streaming_content) == PNG

    # Neue Adresse: neues Favicon, das alte ist weg.
    old = settings.DATA_DIR / "links" / LinkedApp.objects.get().favicon
    netz.pages["https://neu.example/"] = (200, HTML, b"")
    client.put(f"/api/apps/links/{link['id'].split('.', 1)[1]}", data=json.dumps({"url": "https://neu.example/"}),
               content_type="application/json")
    assert not old.exists() and LinkedApp.objects.get().favicon == ""


def test_ohne_anmeldung_nichts(client, db, netz):
    assert client.get("/api/apps").status_code == 401
    assert post(client, "/api/apps/links/check", {"url": "https://x.example/"}).status_code == 401


# --- Link-Pruefung: ohne Abfrage und Anker, Gesamtfrist, Bremse, nur mit Sitzung ---------------------


def test_pruefung_schickt_keine_abfrage_und_keinen_anker_hinaus(client, db, netz):
    netz.pages["https://login.example/magic"] = (200, HTML, b"<title>Seite</title>")
    anmelden(client)
    assert post(client, "/api/apps/links/check", {"url": "https://login.example/magic?token=geheim1#anker"}).json()["title"] == "Seite"
    # Auch beim Anlegen und bei Umleitungen.
    netz.pages["https://login.example/weiter"] = (302, {"location": "/ziel?token=geheim2#x"}, b"")
    netz.pages["https://login.example/ziel"] = (200, HTML, b"<title>Ziel</title>")
    assert post(client, "/api/apps/links", {"url": "https://login.example/weiter?token=geheim3"}).status_code == 200
    assert netz.calls and all("geheim" not in url and "#" not in url and "?" not in url for url in netz.calls), netz.calls


def test_haengende_pruefung_haelt_die_anfrage_nicht(client, db, netz, monkeypatch):
    """Die Frist von httpx gilt je Lesen - ein Dienst, der tropfenweise antwortet, haelt die Anfrage nicht fest."""
    import threading
    import time

    los = threading.Event()

    def haengt(url, own, with_icon=True):
        los.wait(10)
        return link_probe.Probe(reachable=True, frameable=True, detail="")

    monkeypatch.setattr(link_probe, "probe", haengt)
    monkeypatch.setattr(link_probe, "DEADLINE", 0.2)
    anmelden(client)
    start = time.monotonic()
    try:
        answer = post(client, "/api/apps/links/check", {"url": "https://tropf.example/"}).json()
    finally:
        los.set()
    assert answer["reachable"] is False and answer["frameable"] is None
    assert time.monotonic() - start < 3


def test_pruefung_ist_gebremst(client, db, netz, monkeypatch):
    from . import apps_api

    monkeypatch.setattr(apps_api, "PROBE_LIMIT", 1)
    netz.pages["https://seite.example/"] = (200, HTML, b"<title>S</title>")
    anmelden(client)
    assert post(client, "/api/apps/links/check", {"url": "https://seite.example/"}).status_code == 200
    assert post(client, "/api/apps/links/check", {"url": "https://seite.example/"}).status_code == 429
    # Auch das Speichern ruft eine Adresse ab und zaehlt mit.
    assert post(client, "/api/apps/links", {"url": "https://seite.example/"}).status_code == 429

