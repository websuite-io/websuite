"""Die App „Server“: weitergereicht von der Erweiterung - mit einer nachgebauten statt Netz."""

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.outbound import client as client_module

KEY = "lwms_test"


class Erweiterung:
    def __init__(self):
        self.requests = []
        self.status = 200

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("Authorization") != f"Bearer {KEY}":
            return httpx.Response(401, json={"detail": "Falscher Schlüssel."})
        if self.status != 200:
            return httpx.Response(self.status)
        path = request.url.path
        if path == "/api/v2/status/":
            return httpx.Response(200, json={"cpu_percent": 12.5, "ram": None, "disks": [], "primary_disk": None})
        if path == "/api/v2/apps/":
            return httpx.Response(200, json={"apps": [{"id": "nextcloud", "installed": True}],
                                             "installed_count": 1, "can_manage": True,
                                             "catalog_loaded": "load_catalog" in request.url.params,
                                             "catalog_error": None})
        if path == "/api/v2/apps/health/":
            return httpx.Response(200, json={"apps": {"nextcloud": {"health": "running", "detail": []}}})
        if path == "/api/v2/dashboard/cards/":
            return httpx.Response(200, json={"cards": [
                {"id": 1, "title": "Nextcloud", "link": "https://cloud.x", "groups": "", "is_active": True,
                 "app_id": "nextcloud"},
                {"id": 2, "title": "Buchhaltung", "link": "https://buch.x", "groups": "Buchhaltung, Chefs", "is_active": True},
                {"id": 3, "title": "Aus", "link": "https://aus.x", "groups": "", "is_active": False},
            ], "can_add": True})
        if path == "/api/v2/tasks/":
            return httpx.Response(200, json={"tasks": [{"id": "t1", "name": "Nextcloud installieren"}]})
        return httpx.Response(404)


@pytest.fixture(autouse=True)
def ohne_verbindungsdatei(settings):
    """DATA_DIR gilt fuer die ganze Sitzung - eine gespeicherte Verbindung ginge der Umgebung vor."""
    from modules.libreworkspace.backend.connection import connection_path

    connection_path(settings.DATA_DIR).unlink(missing_ok=True)
    yield
    connection_path(settings.DATA_DIR).unlink(missing_ok=True)


@pytest.fixture
def erweiterung(monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    e = Erweiterung()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(e.handler))
    monkeypatch.setattr(client_module, "BACKOFF", (0, 0))
    return e


@pytest.fixture
def freigegeben(settings):
    """Ein Administrator hat den Server unter Einstellungen → Module fuer alle freigegeben."""
    from core.backend.registry.access import write_access

    write_access(settings.DATA_DIR, {"libreworkspace": ("*",)})
    yield
    (settings.DATA_DIR / "module_access.json").unlink(missing_ok=True)


@pytest.fixture
def anmelden(client, db):
    def als(staff: bool, groups=()):
        user = get_user_model().objects.create_user("x", password="geheim123", is_staff=staff)
        for name in groups:
            user.groups.add(Group.objects.get_or_create(name=name)[0])
        client.login(username="x", password="geheim123")
        return client

    return als


def test_abgemeldet_kein_zugang(client, db, erweiterung):
    assert client.get("/api/libreworkspace/status").status_code == 401


def test_normale_konten_kommen_nicht_an_den_server(anmelden, erweiterung):
    """`"access": "admin"` in module.json: ohne Freigabe nur Administratoren (Rechte, 20.10.2026)."""
    konto = anmelden(False)
    for pfad in ("/api/libreworkspace/status", "/api/libreworkspace/apps", "/api/libreworkspace/info",
                 "/api/libreworkspace/v2/status/"):
        assert konto.get(pfad).status_code == 403, pfad
    assert erweiterung.requests == []


def test_die_app_kacheln_bleiben_fuer_alle(anmelden, erweiterung):
    """Nextcloud & Co. im App-Menue kommen ueber /api/apps - nach den Gruppen von Libre Workspace."""
    titel = [a["label"] for a in anmelden(False).get("/api/apps").json()["apps"] if a["origin"] == "libreworkspace"]
    assert titel == ["Nextcloud"]


def test_symbole_der_kacheln_fuer_jedes_konto(anmelden, echo):
    """Der eigene Router mit `everyone=True` - sonst fehlte der Nextcloud-Kachel das Symbol."""
    konto = anmelden(False)
    assert konto.get("/api/libreworkspace-icons/nextcloud").status_code == 200
    assert echo.last.url.path == "/api/v2/apps/nextcloud/icon/"
    assert konto.get("/api/libreworkspace-icons/..%2Fauth").status_code == 404


def test_status_mit_schluessel(anmelden, erweiterung):
    body = anmelden(True).get("/api/libreworkspace/status").json()
    assert body["cpu_percent"] == 12.5
    assert erweiterung.requests[0].headers["Authorization"] == f"Bearer {KEY}"


def test_apps_can_manage_nur_fuer_administratoren(anmelden, erweiterung):
    assert anmelden(False).get("/api/libreworkspace/apps").status_code == 403


def test_apps_can_manage_fuer_administratoren(anmelden, erweiterung):
    assert anmelden(True).get("/api/libreworkspace/apps").json()["can_manage"] is True


def test_katalog_wird_durchgereicht(anmelden, erweiterung):
    assert anmelden(True).get("/api/libreworkspace/apps?load_catalog=true").json()["catalog_loaded"] is True


def test_zustand(anmelden, erweiterung):
    body = anmelden(True).get("/api/libreworkspace/apps/health").json()
    assert body["apps"]["nextcloud"]["health"] == "running"


def test_aufgaben_nur_fuer_administratoren(anmelden, erweiterung):
    assert anmelden(False).get("/api/libreworkspace/tasks").status_code == 403


def test_aufgaben_fuer_administratoren(anmelden, erweiterung):
    assert anmelden(True).get("/api/libreworkspace/tasks").json()["tasks"][0]["id"] == "t1"


def test_kacheln_nach_gruppen(anmelden, erweiterung, freigegeben):
    titel = [c["title"] for c in anmelden(False).get("/api/libreworkspace/cards").json()["cards"]]
    assert titel == ["Nextcloud"]


def test_kacheln_mit_passender_gruppe(anmelden, erweiterung, freigegeben):
    titel = [c["title"] for c in anmelden(False, ["Chefs"]).get("/api/libreworkspace/cards").json()["cards"]]
    assert titel == ["Nextcloud", "Buchhaltung"]


def test_administratoren_sehen_alle_aktiven_kacheln(anmelden, erweiterung):
    titel = [c["title"] for c in anmelden(True).get("/api/libreworkspace/cards").json()["cards"]]
    assert titel == ["Nextcloud", "Buchhaltung"]


def test_kacheln_als_apps_des_systems_mit_zustand(anmelden, erweiterung):
    apps = [a for a in anmelden(False).get("/api/apps").json()["apps"] if a["origin"] == "libreworkspace"]
    assert [(a["id"], a["label"], a["state"]) for a in apps] == [("libreworkspace.1", "Nextcloud", "running")]


def test_ohne_zustand_bleiben_die_apps(anmelden, erweiterung, monkeypatch):
    handler = erweiterung.handler

    def ohne_health(request):
        return httpx.Response(500) if request.url.path == "/api/v2/apps/health/" else handler(request)

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(ohne_health))
    apps = [a for a in anmelden(False).get("/api/apps").json()["apps"] if a["origin"] == "libreworkspace"]
    assert [(a["label"], a["state"]) for a in apps] == [("Nextcloud", "")]


def test_ohne_schluessel_eine_klare_meldung(anmelden, erweiterung, monkeypatch):
    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY")
    antwort = anmelden(True).get("/api/libreworkspace/status")
    assert antwort.status_code == 503
    assert "nicht eingerichtet" in antwort.json()["detail"]


def test_falscher_schluessel(anmelden, erweiterung, monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "falsch")
    antwort = anmelden(True).get("/api/libreworkspace/status")
    assert antwort.status_code == 502
    assert "lehnt den Schlüssel ab" in antwort.json()["detail"]


def test_erweiterung_nicht_erreichbar(anmelden, erweiterung):
    erweiterung.status = 503
    antwort = anmelden(True).get("/api/libreworkspace/status")
    assert antwort.status_code == 503
    assert "antwortet nicht" in antwort.json()["detail"]


def test_info(anmelden, erweiterung):
    body = anmelden(True).get("/api/libreworkspace/info").json()
    assert body["configured"] is True and body["is_staff"] is True


def test_schluessel_steht_nicht_im_protokoll(anmelden, erweiterung):
    from core.backend.platform.models import OutboundCall

    anmelden(True).get("/api/libreworkspace/tasks")
    for call in OutboundCall.objects.all():
        assert KEY not in f"{call.path}{call.error}"


# --- Durchgang /v2/ ------------------------------------------------------------


class Echo:
    """Gibt zurueck, was ankam - und auf Wunsch einen Status."""

    def __init__(self):
        self.last = None
        self.status = 200
        self.body = {"ok": True}

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("Authorization") != f"Bearer {KEY}":
            return httpx.Response(401, json={"detail": "Falscher Schlüssel."})
        self.last = request
        return httpx.Response(self.status, json=self.body)


@pytest.fixture
def echo(monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", KEY)
    e = Echo()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(e.handler))
    return e


@pytest.mark.parametrize("pfad", ["status/", "apps/", "apps/health/", "footer/", "apps/nextcloud/icon/"])
def test_durchgang_lesen_mit_freigabe(anmelden, echo, pfad, freigegeben):
    assert anmelden(False).get(f"/api/libreworkspace/v2/{pfad}").status_code == 200
    assert echo.last.url.path == f"/api/v2/{pfad}"


@pytest.mark.parametrize("methode, pfad", [
    ("get", "tasks/"), ("get", "dashboard/cards/"), ("get", "apps/nextcloud/"),
    ("post", "apps/nextcloud/action/"), ("delete", "dashboard/cards/3/"), ("post", "tasks/t1/cancel/"),
    # Benutzer und Gruppen von Libre Workspace
    ("get", "users/"), ("post", "users/"), ("patch", "users/anna/"), ("post", "users/anna/password/"),
    ("delete", "users/anna/"), ("get", "groups/"), ("put", "groups/vertrieb/members/"),
])
def test_durchgang_sonst_nur_administratoren(anmelden, echo, methode, pfad):
    antwort = getattr(anmelden(False), methode)(f"/api/libreworkspace/v2/{pfad}")
    assert antwort.status_code == 403
    assert echo.last is None


@pytest.mark.parametrize("pfad", ["auth/session/", "setup/start/", "branding/", "apps/../auth/session/"])
def test_durchgang_nie(anmelden, echo, pfad):
    assert anmelden(True).get(f"/api/libreworkspace/v2/{pfad}").status_code in (403, 404)
    assert echo.last is None


def test_durchgang_aktion_mit_json(anmelden, echo):
    echo.status, echo.body = 202, {"app_id": "matrix", "action": "update", "task": None}
    antwort = anmelden(True).post("/api/libreworkspace/v2/apps/matrix/action/", {"action": "update"},
                                  content_type="application/json")
    assert antwort.status_code == 202 and antwort.json()["action"] == "update"
    assert echo.last.method == "POST"
    assert echo.last.content == b'{"action": "update"}'


def test_durchgang_reicht_fehler_durch(anmelden, echo):
    echo.status = 409
    echo.body = {"error": {"code": "hardware_insufficient", "detail": "Zu wenig RAM", "shortfalls": []}}
    antwort = anmelden(True).post("/api/libreworkspace/v2/apps/x/action/", {"action": "install"},
                                  content_type="application/json")
    assert antwort.status_code == 409
    assert antwort.json()["error"]["code"] == "hardware_insufficient"


def test_durchgang_abfrage(anmelden, echo):
    anmelden(True).get("/api/libreworkspace/v2/dashboard/cards/?include_hidden=1")
    assert echo.last.url.params["include_hidden"] == "1"


def test_durchgang_formular_mit_symbol(anmelden, echo):
    from django.core.files.uploadedfile import SimpleUploadedFile

    bild = SimpleUploadedFile("icon.png", b"\x89PNG-daten", content_type="image/png")
    antwort = anmelden(True).post("/api/libreworkspace/v2/dashboard/cards/",
                                  {"title": "Wiki", "link": "https://wiki.x", "icon": bild})
    assert antwort.status_code == 200
    ankunft = echo.last.content
    assert echo.last.headers["content-type"].startswith("multipart/form-data; boundary=")
    assert b'name="title"' in ankunft and b"Wiki" in ankunft
    assert b'filename="icon.png"' in ankunft and b"\x89PNG-daten" in ankunft


def test_durchgang_braucht_csrf(client, db, echo):
    from django.test import Client

    get_user_model().objects.create_user("y", password="geheim123", is_staff=True)
    streng = Client(enforce_csrf_checks=True)
    streng.login(username="y", password="geheim123")
    antwort = streng.post("/api/libreworkspace/v2/apps/x/action/", {"action": "install"},
                          content_type="application/json")
    assert antwort.status_code == 403
    assert echo.last is None


def test_info_portal_nur_fuer_administratoren(anmelden, erweiterung, monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_PORTAL_URL", "https://portal.x/")
    assert anmelden(True).get("/api/libreworkspace/info").json()["portal_url"] == "https://portal.x"


# --- Verbindung in der Oberflaeche


def test_verbindung_nur_fuer_administratoren(anmelden, erweiterung):
    assert anmelden(False).get("/api/libreworkspace/connection").status_code == 403


def test_verbindung_speichern_schluessel_nicht_lesbar(anmelden, erweiterung, monkeypatch, settings):
    import json

    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY")
    c = anmelden(True)
    assert c.get("/api/libreworkspace/connection").json()["has_key"] is False
    antwort = c.put("/api/libreworkspace/connection",
                    data=json.dumps({"url": "http://127.0.0.1:11124", "portal_url": "https://portal.x", "key": KEY}),
                    content_type="application/json").json()
    assert antwort["has_key"] is True and antwort["portal_url"] == "https://portal.x"
    assert KEY not in json.dumps(antwort)
    # Die Datei geht vor, und ohne Schluessel im Rumpf bleibt der alte.
    c.put("/api/libreworkspace/connection", data=json.dumps({"url": "http://127.0.0.1:11124"}),
          content_type="application/json")
    assert c.post("/api/libreworkspace/connection/test").json() == {"ok": True, "detail": ""}
    assert c.get("/api/libreworkspace/status").status_code == 200


def test_verbindung_pruefen_meldet_den_fehler(anmelden, erweiterung, monkeypatch):
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "falsch")
    body = anmelden(True).post("/api/libreworkspace/connection/test").json()
    assert body["ok"] is False and "Schlüssel" in body["detail"]


def test_verbindung_nur_mit_http(anmelden, erweiterung):
    import json

    antwort = anmelden(True).put("/api/libreworkspace/connection", data=json.dumps({"url": "ftp://x"}),
                                 content_type="application/json")
    assert antwort.status_code == 400


def test_verbindung_schluessel_nicht_an_fremde_adresse(anmelden, erweiterung, monkeypatch):
    """http nur zu dieser Maschine; eine neue Adresse bekommt den alten Schluessel nicht (Review 21.10.2026)."""
    import json

    monkeypatch.delenv("MODULSTACK_LW_EXT_KEY")
    c = anmelden(True)

    def put(body):
        return c.put("/api/libreworkspace/connection", data=json.dumps(body), content_type="application/json")

    assert put({"url": "http://10.0.0.5:11124", "key": KEY}).status_code == 400
    assert put({"url": "http://127.0.0.1:11124", "key": KEY}).json()["has_key"] is True
    assert put({"url": "https://anderer.example"}).json()["has_key"] is False
