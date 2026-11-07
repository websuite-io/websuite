"""Webseiten 0.1: Seiten, Pruefungen, Plugin-Bericht, Verbindungsart, Aufgaben."""

import io
import json
import zipfile
from datetime import timedelta

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS, SCHEDULES

from . import checks, wordpress
from .models import Website, WebsiteCheck, normalize_url


@pytest.fixture
def mitarbeiter(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    return client


@pytest.fixture
def netz(monkeypatch):
    """Ein erfundenes Netz: `antworten[pfad] = (status, body, headers)`; ohne Eintrag kein Server."""
    antworten: dict = {}

    def handler(request: httpx.Request):
        key = f"{request.url.host}{request.url.path}"
        if request.url.params.get("rest_route"):
            key = f"{request.url.host}?{request.url.params['rest_route']}"
        if key not in antworten:
            raise httpx.ConnectError("kein Server", request=request)
        status, body, headers = antworten[key]
        if callable(body):
            return body(request)
        return httpx.Response(status, json=body if isinstance(body, (dict, list)) else None,
                              text=body if isinstance(body, str) else None, headers=headers or {})

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(checks, "certificate", lambda url: (timezone.now() + timedelta(days=60), "Let's Encrypt", ""))
    return antworten


def test_adresse_wird_vereinheitlicht(db):
    assert normalize_url("beispiel.de/") == "https://beispiel.de"
    assert normalize_url("http://beispiel.de/blog/") == "http://beispiel.de/blog/"
    seite = Website.objects.create(name="", url="beispiel.de")
    assert (seite.name, seite.url) == ("beispiel.de", "https://beispiel.de")


def test_erreichbar_mit_weiterleitung(netz, db):
    netz["beispiel.de/"] = (301, "", {"location": "https://beispiel.de/de/"})
    netz["beispiel.de/de/"] = (200, "<html>", None)
    ergebnis = checks.check_reachability("https://beispiel.de")
    assert ergebnis.status == Website.OK
    assert ergebnis.http_status == 200
    assert ergebnis.cert_issuer == "Let's Encrypt"


def test_fehler_und_nicht_erreichbar(netz, db):
    netz["kaputt.de/"] = (500, "", None)
    assert checks.check_reachability("kaputt.de").status == Website.ERROR
    weg = checks.check_reachability("weg.de")
    assert weg.status == Website.DOWN and "nicht erreichbar" in weg.detail


def test_ungueltiges_zertifikat_ist_ein_fehler(netz, monkeypatch, db):
    netz["selbst.de/"] = (200, "<html>", None)
    monkeypatch.setattr(checks, "certificate", lambda url: (None, "", "Zertifikat ungültig: self-signed"))
    assert checks.check_reachability("selbst.de").status == Website.ERROR


def test_aufgabe_speichert_stand_und_verlauf(netz, db):
    netz["eins.de/"] = (200, "<html>", None)
    eins = Website.objects.create(name="Eins", url="eins.de")
    zwei = Website.objects.create(name="Zwei", url="zwei.de")
    alt = WebsiteCheck.objects.create(website=eins, status=Website.OK)
    WebsiteCheck.objects.filter(pk=alt.pk).update(created_at=timezone.now() - timedelta(days=40))

    ergebnis = checks.check_all_reachability()
    assert "1 Läuft" in ergebnis and "1 Nicht erreichbar" in ergebnis
    eins.refresh_from_db()
    zwei.refresh_from_db()
    assert eins.status == Website.OK and eins.problem_since is None and eins.cert_expires_at
    assert zwei.status == Website.DOWN and zwei.problem_since is not None
    assert not WebsiteCheck.objects.filter(pk=alt.pk).exists()  # aelter als 30 Tage
    assert WebsiteCheck.objects.count() == 2

    seit = zwei.problem_since
    checks.check_all_reachability()
    zwei.refresh_from_db()
    assert zwei.problem_since == seit  # bleibt, solange das Problem bleibt


BERICHT = {
    "plugin_version": "0.1.0", "wp_version": "6.8.1", "php_version": "8.3.4",
    "updates": {
        "core": [{"name": "WordPress", "version": "6.8.1", "new_version": "6.8.2"}],
        "plugins": [{"name": "Yoast SEO", "version": "25.0", "new_version": "25.1"}],
        "themes": [],
    },
    "health": {"good": 17, "recommended": 3, "critical": 1},
}


def verbindung(url="https://wp.de", username="admin", secret="abcd efgh"):
    return Connection.objects.create(kind="wordpress", label="WP", url=url, secret=secret, options={"username": username})


def test_bericht_des_plugins(netz, db):
    netz["wp.de/wp-json/websuite/v1/status"] = (200, BERICHT, None)
    seite = Website.objects.create(name="WP", url="wp.de", connection_id=str(verbindung().id))
    checks.check_wordpress(seite)
    seite.refresh_from_db()
    assert (seite.wp_version, seite.php_version, seite.updates_count) == ("6.8.1", "8.3.4", 2)
    assert seite.updates["plugins"][0]["new_version"] == "25.1"
    assert seite.health == {"good": 17, "recommended": 3, "critical": 1}
    assert seite.wordpress_error == ""


@pytest.mark.parametrize(("ping", "grund"), [
    ({"received": {"authorization": True}, "app_passwords": {"available": False, "in_use": True}}, "abgeschaltet"),
    ({"received": {"authorization": True}, "app_passwords": {"available": True, "in_use": False}}, "noch kein Anwendungspasswort"),
    ({"received": {"authorization": False, "websuite": False}, "app_passwords": {"available": True, "in_use": True}}, "kommt bei WordPress nicht an"),
    ({"received": {"authorization": False, "websuite": True}, "app_passwords": {"available": True, "in_use": True}}, "falsch"),
])
def test_ping_sagt_warum_niemand_angemeldet_ist(netz, db, ping, grund):
    netz["wp.de/wp-json/websuite/v1/status"] = (401, {"code": "rest_forbidden"}, None)
    netz["wp.de/wp-json/websuite/v1/ping"] = (200, {"plugin_version": "0.2.2", **ping}, None)
    with pytest.raises(wordpress.WordPressError, match=grund):
        wordpress.fetch_status("https://wp.de", "admin", "pw")


def test_anmeldung_geht_auch_als_eigene_kopfzeile(netz, db):
    gesehen = {}

    def antwort(request):
        gesehen.update(request.headers)
        return httpx.Response(200, json=BERICHT)

    netz["wp.de/wp-json/websuite/v1/status"] = (200, antwort, None)
    wordpress.fetch_status("https://wp.de", "admin", "ab cd")
    # Beide gleich: was `Authorization` verliert, nimmt das Plugin aus der eigenen Kopfzeile.
    assert gesehen["x-websuite-authorization"] == gesehen["authorization"] == "Basic YWRtaW46YWIgY2Q="


def test_ohne_permalinks_ueber_rest_route(netz, db):
    netz["wp.de?/websuite/v1/status"] = (200, BERICHT, None)
    netz["wp.de/wp-json/websuite/v1/status"] = (404, {}, None)
    assert wordpress.fetch_status("https://wp.de", "admin", "pw")["wp_version"] == "6.8.1"


@pytest.mark.parametrize(("status", "body", "grund"), [
    (404, {}, "fehlt"),
    (401, {"code": "incorrect_password"}, "Anwendungspasswort falsch"),
    (401, {"code": "rest_forbidden"}, "Benutzer oder Anwendungspasswort"),
    (403, {"code": "rest_forbidden"}, "kein Administrator"),
    (500, {}, "500"),
])
def test_fehler_des_plugins_stehen_an_der_seite(netz, db, status, body, grund):
    netz["wp.de/wp-json/websuite/v1/status"] = (status, body, None)
    netz["wp.de?/websuite/v1/status"] = (status, body, None)
    seite = Website.objects.create(name="WP", url="wp.de", connection_id=str(verbindung().id))
    checks.check_wordpress(seite)
    seite.refresh_from_db()
    assert grund in seite.wordpress_error


def test_verbindungsart_und_pruefung(netz, db):
    assert "wordpress" in CONNECTION_KINDS
    netz["wp.de/wp-json/websuite/v1/status"] = (200, BERICHT, None)
    assert wordpress.test_connection(verbindung()) == {"ok": True, "detail": "WordPress 6.8.1"}
    assert wordpress.test_connection(verbindung(username=""))["ok"] is False


def test_aufgaben_sind_angemeldet():
    assert SCHEDULES["webseiten.reachability"].interval_minutes() == 15
    assert SCHEDULES["webseiten.wordpress"].interval_minutes() == 24 * 60


def test_seite_anlegen_und_jetzt_pruefen(mitarbeiter, netz):
    netz["neu.de/"] = (200, "<html>", None)
    antwort = mitarbeiter.post("/api/db/webseiten_sites", data=json.dumps({"name": "Neu", "url": "neu.de"}),
                               content_type="application/json")
    assert antwort.status_code in (200, 201), antwort.content
    seite = Website.objects.get(name="Neu")
    # Den Stand schreiben nur die Pruefungen.
    mitarbeiter.patch(f"/api/db/webseiten_sites?id=eq.{seite.id}", data=json.dumps({"status": "ok"}),
                      content_type="application/json")
    seite.refresh_from_db()
    assert seite.status == Website.UNKNOWN

    antwort = mitarbeiter.post(f"/api/webseiten/{seite.id}/check")
    assert antwort.json() == {"status": "ok", "wordpress_error": ""}


def test_probe_erkennt_wordpress_und_plugin(netz, db):
    netz["wp.de/wp-json/"] = (200, {"namespaces": ["oembed/1.0", "wp/v2"], "url": "https://wp.de/cms"}, None)
    assert wordpress.probe("wp.de") == {"wordpress": True, "plugin": False, "admin": "https://wp.de/cms/wp-admin/"}
    netz["wp.de/wp-json/"] = (200, {"namespaces": ["wp/v2", "websuite/v1"], "url": "https://wp.de"}, None)
    assert wordpress.probe("https://wp.de/")["plugin"] is True


def test_probe_folgt_weiterleitung_und_rest_route(netz, db):
    netz["wp.de/wp-json/"] = (301, "", {"location": "https://www.wp.de/wp-json/?_fields=namespaces,url"})
    netz["www.wp.de/wp-json/"] = (404, "", None)
    netz["wp.de?/"] = (200, {"namespaces": ["wp/v2", "websuite/v1"], "url": "javascript:x"}, None)
    assert wordpress.probe("https://wp.de") == {"wordpress": True, "plugin": True, "admin": "https://wp.de/wp-admin/"}


def test_probe_ohne_wordpress(netz, mitarbeiter):
    netz["kein-wp.de/wp-json/"] = (200, "<html>", None)
    netz["kein-wp.de/"] = (200, "<html>", None)
    antwort = mitarbeiter.get("/api/webseiten/probe", {"url": "https://kein-wp.de"})
    assert antwort.json() == {"wordpress": False, "plugin": False, "admin": ""}
    # Nicht erreichbar ist auch kein WordPress - und keine Fehlermeldung.
    assert mitarbeiter.get("/api/webseiten/probe", {"url": "https://weg.de"}).json()["wordpress"] is False
    assert mitarbeiter.get("/api/webseiten/probe").status_code == 400


def test_plugin_als_zip(mitarbeiter):
    antwort = mitarbeiter.get("/api/webseiten/plugin.zip")
    assert antwort.status_code == 200
    namen = zipfile.ZipFile(io.BytesIO(antwort.content)).namelist()
    assert "websuite/websuite.php" in namen and "websuite/assets/campaigns.js" in namen


# --- Umami (0.2) ---------------------------------------------------------------


@pytest.fixture
def umami_netz(monkeypatch):
    """Ein erfundenes Umami 3: Websites, stats mit Vergleich, pageviews je Tag, metrics."""
    gesehen = []

    def handler(request: httpx.Request):
        gesehen.append(request)
        if request.headers.get("authorization") != "Bearer umami_geheim":
            return httpx.Response(401, json={"error": "unauthorized"})
        path = request.url.path
        if path == "/api/websites":
            return httpx.Response(200, json={"data": [{"id": "w1", "name": "Beispiel", "domain": "www.beispiel.de"},
                                                       {"id": "w2", "name": "Anders", "domain": "anders.de"}], "count": 2})
        if path.endswith("/stats"):
            return httpx.Response(200, json={"pageviews": 300, "visitors": 120, "visits": 150, "bounces": 60,
                                             "totaltime": 9000, "comparison": {"pageviews": 200, "visitors": 100,
                                                                               "visits": 110, "bounces": 50, "totaltime": 8000}})
        if path.endswith("/pageviews"):
            return httpx.Response(200, json={"pageviews": [{"x": "2026-10-18 00:00:00", "y": 40}, {"x": "2026-10-19 00:00:00", "y": 30}],
                                             "sessions": [{"x": "2026-10-18 00:00:00", "y": 12}, {"x": "2026-10-19 00:00:00", "y": 9}]})
        if path.endswith("/metrics"):
            return httpx.Response(200, json=[{"x": "herbst", "y": 7}, {"x": None, "y": 3}])
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    return gesehen


def umami_verbindung():
    return Connection.objects.create(kind="umami", label="Umami", url="https://umami.example", secret="umami_geheim")


def test_umami_verbindung_und_vorschlag(umami_netz, db):
    from . import umami

    assert "umami" in CONNECTION_KINDS
    pruefung = umami.test_connection(umami_verbindung())
    assert pruefung["ok"] and pruefung["extra"]["websites"][0]["id"] == "w1"
    assert umami.suggest(pruefung["extra"]["websites"], "https://beispiel.de") == "w1"
    assert umami.test_connection(Connection(kind="umami", url="https://umami.example", secret="falsch", options={}))["ok"] is False


def test_umami2_stats_mit_value_und_prev():
    from .umami import normalize_stats

    alt = normalize_stats({"visitors": {"value": 5, "prev": 3}, "pageviews": {"value": 9, "prev": 4}})
    assert (alt["visitors"], alt["previous"]["visitors"], alt["pageviews"]) == (5, 3, 9)


def test_umami_abgleich_speichert_besucher_und_tage(umami_netz, db):
    from .models import WebsiteDay

    seite = Website.objects.create(name="B", url="beispiel.de", umami_connection_id=str(umami_verbindung().id),
                                   umami_website_id="w1")
    assert "1 Seiten mit Umami" in checks.check_all_umami()
    seite.refresh_from_db()
    assert (seite.visitors_today, seite.visitors_7d, seite.visitors_prev_7d, seite.pageviews_7d) == (120, 120, 100, 300)
    assert seite.umami_error == ""
    tage = {d.day.isoformat(): (d.visitors, d.pageviews) for d in WebsiteDay.objects.filter(website=seite)}
    assert tage == {"2026-10-18": (12, 40), "2026-10-19": (9, 30)}
    # Ein zweiter Lauf legt nichts doppelt an.
    checks.check_all_umami()
    assert WebsiteDay.objects.filter(website=seite).count() == 2


def test_umami_fehler_steht_an_der_seite(umami_netz, db):
    falsch = Connection.objects.create(kind="umami", label="U", url="https://umami.example", secret="umami_falsch")
    seite = Website.objects.create(name="B", url="beispiel.de", umami_connection_id=str(falsch.id), umami_website_id="w1")
    checks.check_all_umami()
    seite.refresh_from_db()
    assert "API-Schlüssel" in seite.umami_error


@pytest.fixture
def mit_rechten(settings):
    """Anna hat die Rechte der Webseiten (Einstellungen → Gruppen, je Konto)."""
    from core.backend.registry.rights import rights_path, write_rights

    write_rights(settings.DATA_DIR, {"users": {"anna": ["webseiten.analytics", "webseiten.connect"]}})
    yield
    rights_path(settings.DATA_DIR).unlink(missing_ok=True)


def test_ohne_recht_keine_besucherzahlen(mitarbeiter, umami_netz, settings):
    import json

    seite = Website.objects.create(name="B", url="beispiel.de", visitors_7d=42)
    assert mitarbeiter.get(f"/api/webseiten/{seite.id}/analytics?days=7").status_code == 403
    zeilen = mitarbeiter.get("/api/db/webseiten_sites").json()
    assert zeilen[0]["visitors_7d"] is None and zeilen[0]["name"] == "B"
    assert mitarbeiter.get("/api/db/webseiten_days").status_code == 403
    assert mitarbeiter.get("/api/db/webseiten_sites?order=visitors_7d.desc").status_code == 403
    antwort = mitarbeiter.patch(f"/api/db/webseiten_sites?id=eq.{seite.id}", data=json.dumps({"connection_id": "x"}),
                                content_type="application/json")
    assert antwort.status_code == 403
    # Auch nicht ueber einen Filter beim Aendern oder Loeschen erraten (Review 21.10.2026).
    raten = mitarbeiter.patch("/api/db/webseiten_sites?visitors_7d=gte.40", data=json.dumps({}),
                              content_type="application/json")
    assert raten.status_code == 403
    assert mitarbeiter.delete("/api/db/webseiten_sites?visitors_7d=gte.999999").status_code == 403
    # Den Namen aendern darf jeder - das ist Teamarbeit.
    assert mitarbeiter.patch(f"/api/db/webseiten_sites?id=eq.{seite.id}", data=json.dumps({"notes": "neu"}),
                             content_type="application/json").status_code == 200


def test_mit_recht_die_zahlen(mitarbeiter, mit_rechten):
    Website.objects.create(name="B", url="beispiel.de", visitors_7d=42)
    assert mitarbeiter.get("/api/db/webseiten_sites").json()[0]["visitors_7d"] == 42
    assert mitarbeiter.get("/api/db/webseiten_days").status_code == 200


def test_analytics_fuer_die_detailseite(mitarbeiter, umami_netz, mit_rechten):
    seite = Website.objects.create(name="B", url="beispiel.de", umami_connection_id=str(umami_verbindung().id),
                                   umami_website_id="w1")
    daten = mitarbeiter.get(f"/api/webseiten/{seite.id}/analytics?days=7").json()
    assert daten["stats"]["visitors"] == 120 and daten["stats"]["previous"]["visitors"] == 100
    assert daten["series"][0] == {"day": "2026-10-18", "pageviews": 40, "visitors": 12}
    assert daten["umami_url"] == "https://umami.example/websites/w1"
    gruppe = mitarbeiter.get(f"/api/webseiten/{seite.id}/analytics/utm_campaign?days=7").json()
    assert gruppe["rows"][0] == {"x": "herbst", "y": 7}
    assert mitarbeiter.get(f"/api/webseiten/{seite.id}/analytics/quatsch").status_code == 404
    ohne = Website.objects.create(name="C", url="c.de")
    assert mitarbeiter.get(f"/api/webseiten/{ohne.id}/analytics").status_code == 409
    liste = mitarbeiter.get(f"/api/webseiten/umami/{seite.umami_connection_id}/websites?url=https://beispiel.de").json()
    assert liste["suggested"] == "w1"


def test_public_besucher_je_kampagne(umami_netz, db):
    from datetime import datetime, timedelta, timezone as tz

    from modules.webseiten.public import visitors_by_campaign

    Website.objects.create(name="B", url="beispiel.de", umami_connection_id=str(umami_verbindung().id), umami_website_id="w1")
    jetzt = datetime.now(tz.utc)
    assert visitors_by_campaign(jetzt - timedelta(days=7), jetzt) == {"herbst": 7}


def test_weg_einer_besucher_kennung(monkeypatch, db):
    from datetime import datetime, timedelta, timezone as tz

    from modules.webseiten.public import visitor_journey

    gefragt = []

    def handler(request: httpx.Request):
        gefragt.append((request.url.path, dict(request.url.params)))
        if request.url.path.endswith("/sessions"):
            treffer = request.url.params.get("distinctId") == "v-42"
            return httpx.Response(200, json={"data": [{"id": "s1"}] if treffer else [], "count": int(treffer)})
        if request.url.path.endswith("/s1/activity"):
            return httpx.Response(200, json=[
                {"createdAt": "2026-10-18T09:00:05Z", "urlPath": "/preise", "urlQuery": "", "referrerDomain": "",
                 "eventId": "e2", "eventType": 1, "eventName": "", "visitId": "b1"},
                {"createdAt": "2026-10-18T09:00:00Z", "urlPath": "/", "urlQuery": "utm_source=facebook&utm_campaign=herbst",
                 "referrerDomain": "facebook.com", "eventId": "e1", "eventType": 1, "eventName": "", "visitId": "b1"},
                {"createdAt": "2026-10-18T09:03:00Z", "urlPath": "/kontakt", "urlQuery": "", "referrerDomain": "",
                 "eventId": "e3", "eventType": 2, "eventName": "Formular abgeschickt", "visitId": "b1"},
            ])
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    Website.objects.create(name="B", url="beispiel.de", umami_connection_id=str(umami_verbindung().id), umami_website_id="w1")
    jetzt = datetime.now(tz.utc)
    weg = visitor_journey("v-42", jetzt - timedelta(days=90), jetzt)
    assert [e["path"] for e in weg["events"]] == ["/", "/preise", "/kontakt"]
    assert weg["events"][2] | {} == {**weg["events"][2], "kind": "event", "name": "Formular abgeschickt", "site": "B"}
    assert visitor_journey("unbekannt", jetzt - timedelta(days=90), jetzt) == {"events": [], "errors": []}
    assert any(p == {"distinctId": "v-42", "startAt": p["startAt"], "endAt": p["endAt"]} for _, p in gefragt
               if "startAt" in p and "distinctId" in p)


# --- Schreibrechte auch beim Einspielen (Review w3 vom 21.10.2026, F6) ---------------------------


def _einspielen(client, rows):
    data = {"format": "modulstack-backup", "version": 2, "data": {"webseiten_sites": rows}, "files": []}
    upload = io.BytesIO(json.dumps(data).encode())
    upload.name = "sicherung.json"
    return client.post("/api/account/import", {"file": upload, "mode": "merge"})


@pytest.mark.parametrize("feld", ["connection_id", "umami_connection_id", "umami_website_id"])
def test_import_ohne_recht_setzt_keine_verbindung(mitarbeiter, feld):
    import uuid

    neu = {"id": str(uuid.uuid4()), "name": "Neu", "url": "https://neu.example"}
    ok = {"id": str(uuid.uuid4()), "name": "Harmlos", "url": "https://harmlos.example", feld: ""}
    response = _einspielen(mitarbeiter, [ok, {**neu, feld: "x"}])
    assert response.status_code == 403, response.content
    assert not Website.objects.exists()  # auch die harmlose Zeile nicht - keine Teiländerung


def test_import_mit_recht_stellt_alles_wieder_her(mitarbeiter, mit_rechten):
    import uuid

    row = {"id": str(uuid.uuid4()), "name": "Voll", "url": "https://voll.example", "connection_id": "c1",
           "umami_connection_id": "c2", "umami_website_id": "w1"}
    assert _einspielen(mitarbeiter, [row]).status_code == 200
    site = Website.objects.get()
    assert (site.connection_id, site.umami_connection_id, site.umami_website_id) == ("c1", "c2", "w1")


def test_api_und_import_entscheiden_gleich(mitarbeiter):
    api = mitarbeiter.post("/api/db/webseiten_sites", data=json.dumps({"name": "A", "url": "https://a.example",
                                                                      "connection_id": "x"}),
                           content_type="application/json")
    assert api.status_code == 403


def test_zertifikat_verbindet_zur_geprueften_adresse(monkeypatch):
    """Kein zweites Aufloesen fuer den Zertifikats-Socket (Review w3 vom 21.10.2026, F7)."""
    import socket as socket_module

    antworten = iter([[(socket_module.AF_INET, 1, 6, "", ("93.184.216.34", 443))],
                      [(socket_module.AF_INET, 1, 6, "", ("127.0.0.1", 443))]])  # zweite Antwort: Rebinding
    monkeypatch.setattr(outbound, "_transport", httpx.HTTPTransport())
    monkeypatch.setattr(socket_module, "getaddrinfo", lambda *a, **k: next(antworten))
    verbunden = []

    def connect(address, timeout=None):
        verbunden.append(address)
        raise OSError("kein Netz im Test")

    monkeypatch.setattr(checks.socket, "create_connection", connect)
    assert checks.certificate("https://beispiel.example/") == (None, "", "")
    assert verbunden == [("93.184.216.34", 443)]


def test_zertifikat_ins_interne_netz_gar_nicht(monkeypatch):
    import socket as socket_module

    monkeypatch.setattr(outbound, "_transport", httpx.HTTPTransport())
    monkeypatch.setattr(socket_module, "getaddrinfo", lambda *a, **k: [(socket_module.AF_INET, 1, 6, "", ("10.0.0.5", 443))])
    verbunden = []
    monkeypatch.setattr(checks.socket, "create_connection", lambda *a, **k: verbunden.append(a))
    assert checks.certificate("https://intern.example/") == (None, "", "") and verbunden == []


def test_zertifikat_auf_einer_demo_gar_nicht(db, settings, monkeypatch):
    """Auf einer Demo-Instanz baut auch die Pruefung des Zertifikats keine Verbindung auf."""
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    verbunden = []
    monkeypatch.setattr(checks.socket, "create_connection", lambda *a, **k: verbunden.append(a))
    assert checks.certificate("https://beispiel.example/") == (None, "", "")
    result = checks.check_reachability("https://beispiel.example/")
    assert result.status == Website.DOWN and verbunden == []
