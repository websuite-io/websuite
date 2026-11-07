"""Modul Frappe: Client, installierte Apps, require_apps, Pruefung der Verbindung, Rechte der Seite, „aus heisst aus“."""

import json
from urllib.parse import parse_qs, unquote

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.outbound import client as outbound
from core.backend.platform.access import digest, new_secret, session_only_paths
from core.backend.platform.models import ApiKey, Connection
from core.backend.registry import CONNECTION_KINDS, RegistryError
from core.backend.registry.state import ModuleState, is_enabled, write_state

from modules.frappe.public import (
    Denied, Duplicate, FrappeClient, NotConfigured, Rejected, Unreachable, frappe_client, installed_apps, require_apps,
    required_apps,
)

from . import requirements
from .instance import test_connection as pruefe_verbindung
from .models import FrappeSettings

PASSWORD = "ein-langes-Passwort-17"

VERSIONS = {
    "frappe": {"title": "Frappe Framework", "version": "16.52.0", "branch": "version-16"},
    "helpdesk": {"title": "Helpdesk", "version": "1.31.0", "branch": "main"},
    "insights": {"title": "Insights", "version": "3.15.1", "branch": "version-3"},
}


class FakeFrappe:
    """Frappe 16 mit Helpdesk und Insights - ohne Frappe CRM."""

    def __init__(self):
        self.down = False
        self.versions_missing = False
        self.requests: list[httpx.Request] = []
        self.users = [{"name": f"user{i}@team.test"} for i in range(450)]

    def handler(self, request: httpx.Request):
        self.requests.append(request)
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        if request.headers.get("authorization") != "token key:geheim":
            return httpx.Response(401, json={})
        path = unquote(request.url.path)
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        if path == "/api/method/frappe.auth.get_logged_user":
            return httpx.Response(200, json={"message": "Administrator"})
        if path == "/api/method/frappe.utils.change_log.get_versions":
            if self.versions_missing:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"message": VERSIONS})
        if path == "/api/method/frappe.apps.get_apps":
            return httpx.Response(200, json={"message": [
                {"name": "helpdesk", "title": "Helpdesk", "route": "/helpdesk"},
                {"name": "insights", "title": "Insights", "route": "https://boese.example/insights"},
            ]})
        if path == "/api/resource/Installed Applications/Installed Applications":
            return httpx.Response(200, json={"data": {"installed_applications": [
                {"app_name": "helpdesk", "app_version": "1.31.0", "git_branch": "main"},
                {"app_name": "frappe", "app_version": "16.52.0", "git_branch": "version-16"},
                {"app_name": "../boese", "app_version": "1"},
            ]}})
        if path == "/api/resource/User":
            start, size = int(query["limit_start"]), int(query["limit_page_length"])
            return httpx.Response(200, json={"data": self.users[start:start + size]})
        if path == "/api/resource/HD Ticket/Doppelt":
            return httpx.Response(409, json={"exc_type": "DuplicateEntryError", "exception": "gibt es schon"})
        if path == "/api/resource/HD Ticket/Kaputt":
            return httpx.Response(417, json={
                "exc_type": "ValidationError", "exception": "frappe.exceptions.ValidationError: Pflichtfeld fehlt",
                "exc": '["Traceback (most recent call last):\\n  File \\"/home/frappe/apps/frappe/app.py\\""]',
                "_server_messages": json.dumps([json.dumps({"message": "<b>Pflichtfeld</b> fehlt"})])})
        if path == "/api/resource/HD Ticket/Sql":
            return httpx.Response(500, json={
                "exc_type": "ProgrammingError",
                "exception": "pymysql.err.ProgrammingError: (1064, \"SELECT `name` FROM `tabUser` WHERE /home/frappe\")"})
        if path.startswith("/api/resource/"):
            return httpx.Response(404, json={"exc_type": "DoesNotExistError"})
        return httpx.Response(404, json={})


@pytest.fixture
def frappe(monkeypatch):
    fake = FakeFrappe()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def verbindung(db):
    return Connection.objects.create(kind="frappe", label="Frappe", url="https://frappe.example", secret="geheim",
                                     options={"api_key": "key", "public_url": "https://frappe.firma.test"})


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)


def angemeldet(user) -> Client:
    client = Client()
    assert client.login(username=user.get_username(), password=PASSWORD)
    return client


# --- Client -----------------------------------------------------------------------------


def test_client_blaettert_und_quotet(frappe, verbindung):
    client = FrappeClient.for_connection(verbindung)
    assert len(client.list("User")) == 450
    assert [r.url.params["limit_start"] for r in frappe.requests] == ["0", "200", "400"]
    assert len(client.list("User", limit=5)) == 5
    assert client.url("HD Ticket", "T/1 ä") == "https://frappe.firma.test/app/hd-ticket/T%2F1%20%C3%A4"
    assert client.url() == "https://frappe.firma.test/app"
    with pytest.raises(ValueError):
        client.page("//boese.example")


def test_client_kodiert_doctype_und_namen_ganz(frappe, verbindung):
    """Ein DocType oder Name mit `/` oder `..` bleibt ein Teil der Adresse unter `/api/resource/`."""
    client = FrappeClient.for_connection(verbindung)
    for doctype, name in (("../method/frappe.auth.get_logged_user", ""), ("HD Ticket", "../../method/x"),
                          ("User/../../method/x", "a")):
        assert client.get(doctype, name or "x", missing_ok=True) is None
    for request in frappe.requests:
        assert request.url.raw_path.startswith(b"/api/resource/"), request.url.raw_path
        assert b"/method/" not in request.url.raw_path and b"/../" not in request.url.raw_path
    for doctype, name in ((".", ""), ("..", ""), ("HD Ticket", ".."), ("HD Ticket", ".")):
        with pytest.raises(Rejected):
            client.get(doctype, name or "x")
        with pytest.raises(Rejected):
            client.list(doctype) if not name else client.update(doctype, name, {})


def test_client_fehlerklassen(frappe, verbindung):
    client = FrappeClient.for_connection(verbindung)
    with pytest.raises(Duplicate):
        client.update("HD Ticket", "Doppelt", {})
    with pytest.raises(Rejected, match="Pflichtfeld"):
        client.update("HD Ticket", "Kaputt", {})
    assert client.get("HD Ticket", "Fehlt", missing_ok=True) is None
    frappe.down = True
    with pytest.raises(Unreachable):
        client.logged_user()
    frappe.down = False
    falsch = FrappeClient("https://frappe.example", "key", "falsch")
    with pytest.raises(Denied):
        falsch.logged_user()
    with pytest.raises(Exception, match="API-Schlüssel"):
        FrappeClient("https://frappe.example", "", "")


def test_fehler_von_frappe_ohne_interna(frappe, verbindung, caplog):
    """`exception` und `exc` (Klassen, SQL, Pfade, Traceback) gehen nur ins Protokoll, nie in die Meldung."""
    import logging

    from modules.frappe.public import FrappeError

    caplog.set_level(logging.INFO, logger="modules.frappe.backend.client")
    client = FrappeClient.for_connection(verbindung)
    with pytest.raises(Rejected) as kaputt:
        client.update("HD Ticket", "Kaputt", {})
    assert str(kaputt.value) == "Pflichtfeld fehlt"
    with pytest.raises(FrappeError) as sql:
        client.update("HD Ticket", "Sql", {})
    for text in ("pymysql", "SELECT", "tabUser", "/home/frappe", "ProgrammingError", "Traceback"):
        assert text not in str(sql.value) and text not in str(kaputt.value)
    assert "pymysql" in caplog.text


# --- Installierte Apps ------------------------------------------------------------------


def test_installierte_apps_aus_get_versions(frappe, verbindung):
    apps = installed_apps(verbindung)
    assert [a["name"] for a in apps] == ["frappe", "helpdesk", "insights"]
    assert apps[2] == {"name": "insights", "title": "Insights", "version": "3.15.1", "branch": "version-3"}


def test_installierte_apps_ohne_get_versions_aus_dem_single(frappe, verbindung):
    frappe.versions_missing = True
    apps = installed_apps(verbindung)
    # Frappe zuerst; ein Name, der keine App sein kann, faellt weg.
    assert [(a["name"], a["version"]) for a in apps] == [("frappe", "16.52.0"), ("helpdesk", "1.31.0")]


def test_installierte_apps_ohne_verbindung(db, frappe):
    with pytest.raises(NotConfigured):
        installed_apps()
    with pytest.raises(NotConfigured):
        frappe_client()


def test_einzige_verbindung_gilt_ohne_wahl(frappe, verbindung):
    assert frappe_client().base == "https://frappe.example"
    Connection.objects.create(kind="frappe", label="Zweite", url="https://zwei.example", secret="x",
                              options={"api_key": "k"})
    with pytest.raises(NotConfigured):
        frappe_client()
    FrappeSettings.objects.update_or_create(pk=1, defaults={"connection_id": str(verbindung.id)})
    assert frappe_client().base == "https://frappe.example"


# --- require_apps -----------------------------------------------------------------------


def test_erweiterungen_melden_ihre_apps(db):
    assert required_apps(enabled_only=False)["tickets.helpdesk"] == ("helpdesk",)
    assert required_apps(enabled_only=False)["crm.frappe_crm"] == ("crm",)


def test_require_apps_prueft(monkeypatch):
    monkeypatch.setattr(requirements, "REQUIRED", {})
    require_apps("kpi.insights", ["insights"])
    require_apps("kpi.insights", ["insights"])  # dasselbe noch einmal schadet nicht
    with pytest.raises(RegistryError):
        require_apps("kpi.insights", ["insights", "erpnext"])
    for falsch in ("KPI", "a.b.c", ""):
        with pytest.raises(RegistryError):
            require_apps(falsch, ["insights"])
    for apps in ([], ["../boese"], ["Insights"]):
        with pytest.raises(RegistryError):
            require_apps("kpi.anders", apps)


def test_status_zeigt_da_und_fehlt(frappe, verbindung, chefin):
    status = angemeldet(chefin).get("/api/frappe/status").json()
    assert status["ok"] and status["user"] == "Administrator" and status["frappe_version"] == "16.52.0"
    assert status["desk_url"] == "https://frappe.firma.test/app"
    urls = {a["name"]: a["url"] for a in status["apps"]}
    # Nur Pfade der Instanz werden zu Links - eine fremde Adresse aus der Antwort nie.
    assert urls == {"frappe": "", "helpdesk": "https://frappe.firma.test/helpdesk", "insights": ""}
    rows = {r["module"]: r for r in status["requirements"]}
    assert rows["tickets.helpdesk"]["apps"] == [{"name": "helpdesk", "installed": True}]
    assert rows["crm.frappe_crm"]["apps"] == [{"name": "crm", "installed": False}]
    assert rows["crm.frappe_crm"]["label"] == "Frappe CRM" and rows["crm.frappe_crm"]["enabled"]
    assert "geheim" not in json.dumps(status)


def test_status_ohne_verbindung_und_bei_fehler(frappe, chefin, db):
    status = angemeldet(chefin).get("/api/frappe/status").json()
    assert not status["configured"] and not status["ok"]
    assert all(app["installed"] is None for row in status["requirements"] for app in row["apps"])
    Connection.objects.create(kind="frappe", label="Frappe", url="https://frappe.example", secret="geheim",
                              options={"api_key": "key"})
    frappe.down = True
    status = angemeldet(chefin).get("/api/frappe/status").json()
    assert status["configured"] and not status["ok"] and "nicht erreichbar" in status["error"]


# --- Verbindung -------------------------------------------------------------------------


def test_verbindungsart_vom_modul_frappe(db):
    art = CONNECTION_KINDS["frappe"]
    assert art.module == "frappe" and {"crm.frappe_crm", "tickets.helpdesk"} <= set(art.modules)
    assert art.shown(is_enabled).label == "frappe.connection.frappe"


def test_pruefung_der_verbindung(frappe, verbindung):
    result = pruefe_verbindung(verbindung)
    assert result["ok"] and "Administrator" in result["detail"] and "16.52.0" in result["detail"]
    assert "helpdesk, insights" in result["detail"]
    assert [r.url.path for r in frappe.requests][0] == "/api/method/frappe.auth.get_logged_user"
    verbindung.secret = "falsch"
    assert not pruefe_verbindung(verbindung)["ok"]


def test_pruefung_ueber_die_api(frappe, verbindung, chefin):
    response = angemeldet(chefin).post(f"/api/connections/{verbindung.id}/test")
    assert response.status_code == 200 and response.json()["ok"], response.content


def test_benutzt_von(frappe, verbindung):
    FrappeSettings.objects.update_or_create(pk=1, defaults={"connection_id": str(verbindung.id)})
    assert "frappe.connection.usedBy" in CONNECTION_KINDS["frappe"].users(verbindung)


# --- Rechte -----------------------------------------------------------------------------


def test_nur_admins(frappe, verbindung, db):
    ben = get_user_model().objects.create_user("ben", password=PASSWORD)
    client = angemeldet(ben)
    assert client.get("/api/frappe/status").status_code == 403
    response = client.put("/api/frappe/settings", data=json.dumps({"connection_id": str(verbindung.id)}),
                          content_type="application/json")
    assert response.status_code == 403
    assert Client().get("/api/frappe/status").status_code == 401
    assert not frappe.requests


def test_nicht_mit_api_schluessel(frappe, verbindung, chefin):
    secret = new_secret()
    ApiKey.objects.create(user=chefin, name="Skript", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    response = Client().get("/api/frappe/status", HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    assert "/api/frappe" in session_only_paths()
    assert not frappe.requests


def test_verbindung_waehlen(frappe, verbindung, chefin):
    client = angemeldet(chefin)
    put = lambda body: client.put("/api/frappe/settings", data=json.dumps(body), content_type="application/json")  # noqa: E731
    assert put({"connection_id": "00000000-0000-0000-0000-000000000000"}).status_code == 400
    andere = Connection.objects.create(kind="nocodb", label="NocoDB", url="https://noco.example", secret="x")
    assert put({"connection_id": str(andere.id)}).status_code == 400
    response = put({"connection_id": str(verbindung.id)})
    assert response.status_code == 200 and response.json()["ok"]
    assert FrappeSettings.load().connection_id == str(verbindung.id)


# --- Aus heisst aus ---------------------------------------------------------------------


def test_aus_heisst_aus(frappe, verbindung, chefin, settings):
    write_state(settings.DATA_DIR, ModuleState(("frappe",), frozenset({"frappe"})))
    assert angemeldet(chefin).get("/api/frappe/status").status_code == 404
    with pytest.raises(NotConfigured):
        frappe_client()
    # Die Art zeigt dann die Texte des naechsten Moduls - und die Erweiterungen, die Frappe brauchen, ruhen.
    shown = CONNECTION_KINDS["frappe"].shown(is_enabled)
    assert shown is None or shown.module != "frappe"
    assert not is_enabled("crm.frappe_crm") and not is_enabled("tickets.helpdesk")
    assert required_apps() == {}
    assert not frappe.requests


def test_fehlertext_ohne_spitze_klammer_zu_bleibt_linear():
    import time

    from .client import _message

    start = time.perf_counter()
    assert _message(httpx.Response(417, json={"message": "<b>Pflichtfeld</b> fehlt"})) == "Pflichtfeld fehlt"
    _message(httpx.Response(417, json={"message": "<a" * 50_000}))
    assert time.perf_counter() - start < 1.0
