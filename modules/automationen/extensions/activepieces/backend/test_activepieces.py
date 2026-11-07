"""Automationen mit Activepieces: einspielen, schalten, aktualisieren, entfernen - gegen ein nachgebautes Activepieces."""

import copy as deep
import json
import shutil

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as client_module
from core.backend.platform import events
from core.backend.platform.models import ApiKey, Connection, Webhook, WebhookDelivery

from .models import ActivepiecesSettings

AP = "https://flows.example.org"
PROJECT = "p1"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


class FakeActivepieces:
    """
    Antwortet wie die REST-API von Activepieces 0.82: Anmeldung mit E-Mail und Passwort, Flows mit
    Operationen, Verbindungen nach `externalId`. Wie dort veroeffentlicht `LOCK_AND_PUBLISH` auch
    einen Flow, dem eine Verbindung fehlt - pruefen muss die WebSuite.
    """

    def __init__(self):
        self.calls = []
        self.flows = {}
        self.connections = {}
        self.runs = {}

    def _flow(self, fid):
        return {**self.flows[fid], "version": deep.deepcopy(self.flows[fid]["version"])}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path.removeprefix("/api/v1"), request.method
        body = json.loads(request.content) if request.content else None
        self.calls.append((method, path, body))
        if path == "/authentication/sign-in":
            if body != {"email": "admin@example.org", "password": "ap-geheim"}:
                return httpx.Response(401, json={"code": "INVALID_CREDENTIALS"})
            return httpx.Response(200, json={"token": "jwt", "projectId": PROJECT})
        if request.headers.get("Authorization") != "Bearer jwt":
            return httpx.Response(401, json={"message": "unauthorized"})
        if path == "/flows" and method == "GET":
            return httpx.Response(200, json={"data": [self._flow(f) for f in self.flows]})
        if path == "/flows" and method == "POST":
            fid = f"f{len(self.flows) + 1}"
            self.flows[fid] = {"id": fid, "projectId": body["projectId"], "status": "DISABLED", "publishedVersionId": None,
                               "version": {"id": f"{fid}-v1", "displayName": body["displayName"], "state": "DRAFT",
                                           "trigger": {"name": "trigger", "type": "EMPTY"}}}
            return httpx.Response(201, json=self._flow(fid))
        if path == "/flow-runs":
            runs = self.runs.get(request.url.params.get("flowId"), [])
            return httpx.Response(200, json={"data": runs[: int(request.url.params.get("limit", 10))]})
        if path == "/app-connections" and method == "GET":
            return httpx.Response(200, json={"data": [{"externalId": k} for k in self.connections]})
        if path == "/app-connections" and method == "POST":
            self.connections[body["externalId"]] = body
            return httpx.Response(201, json={"externalId": body["externalId"]})
        if path.startswith("/flows/"):
            fid = path.split("/")[2]
            if fid not in self.flows:
                return httpx.Response(404, json={"code": "ENTITY_NOT_FOUND"})
            flow = self.flows[fid]
            if method == "GET":
                return httpx.Response(200, json=self._flow(fid))
            if method == "DELETE":
                del self.flows[fid]
                return httpx.Response(204)
            kind, req = body["type"], body["request"]
            if kind == "IMPORT_FLOW":
                if any("lastUpdatedDate" not in step for step in _steps(req["trigger"])):
                    return httpx.Response(400, json={"message": "body/ Invalid input"})
                trigger = deep.deepcopy(req["trigger"])
                for step in _steps(trigger):  # wie Activepieces: genaue Version, Beispieldaten
                    settings = step.get("settings") or {}
                    if "pieceVersion" in settings:
                        settings["pieceVersion"] = settings["pieceVersion"].lstrip("~^")
                        settings["sampleData"] = {}
                version = flow["version"]
                if version["state"] == "LOCKED":
                    version = {"id": f"{fid}-v{int(version['id'].rsplit('v', 1)[1]) + 1}"}
                flow["version"] = {**version, "displayName": req["displayName"], "state": "DRAFT", "trigger": trigger}
            elif kind == "LOCK_AND_PUBLISH":
                flow["version"]["state"], flow["publishedVersionId"], flow["status"] = "LOCKED", flow["version"]["id"], "ENABLED"
            elif kind == "CHANGE_STATUS":
                flow["status"] = req["status"]
            elif kind == "CHANGE_NAME":
                flow["version"]["displayName"] = req["displayName"]
            return httpx.Response(200, json=self._flow(fid))
        return httpx.Response(404, json={"message": "Route not found"})


def _steps(trigger):
    from .provider import steps

    return list(steps(trigger))


@pytest.fixture
def ap(monkeypatch):
    fake = FakeActivepieces()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(fake))
    return fake


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


@pytest.fixture
def verbunden(db):
    connection = Connection.objects.create(kind="activepieces", label="Activepieces", url=AP, secret="ap-geheim",
                                           options={"username": "admin@example.org"})
    settings = ActivepiecesSettings.load()
    settings.connection_id = str(connection.id)
    settings.save()
    return connection


def post(client, path, body=None, method="post"):
    return getattr(client, method)(path, data=json.dumps(body or {}), content_type="application/json")


def install(client, template):
    return post(client, "/api/automationen/installed", {"provider": "activepieces", "template": template})


def automations(client) -> list[dict]:
    return client.get("/api/automationen").json()["automations"]


def find_step(flow: dict, name: str) -> dict:
    return next(s for s in _steps(flow["version"]["trigger"]) if s["name"] == name)


def test_katalog_und_noch_nicht_verbunden(admin):
    data = admin.get("/api/automationen").json()
    assert {"name": "activepieces", "label": "automationen.activepieces.label", "ready": False} in data["providers"]
    ids = {t["id"] for t in data["catalog"] if t["provider"] == "activepieces"}
    assert ids >= {"crm.neuer_lead_begruessen", "crm.lead_gewonnen", "crm.lead_ohne_kontakt"}
    assert install(admin, "crm.lead_ohne_kontakt").status_code == 409


def test_jede_vorlage_hat_einen_flow():
    from modules.automationen.public import Template

    from .provider import TEMPLATES, needed, trigger_for

    found = sorted(TEMPLATES.glob("*/*/vorlage.json"))
    assert len(found) == 5
    for path in found:
        meta = json.loads(path.read_text(encoding="utf-8"))
        template = Template(id=f"{path.parent.parent.name}.{path.parent.name}", provider="activepieces",
                            version=meta["version"], folder=path.parent, events=tuple(meta.get("events", [])))
        trigger = trigger_for(template, base_url="https://websuite.example.org")
        assert trigger["type"] == "PIECE_TRIGGER" and "__" not in json.dumps(trigger)
        webhook = trigger["settings"]["pieceName"] == "@activepieces/piece-webhook"
        assert webhook == bool(template.events), template.id
        assert set(needed(trigger)) <= {"websuite", "smtp"}
        # Den Schluessel nur aus der Verbindung - nie im Flow selbst.
        assert "ms_" not in json.dumps(trigger)


def test_einspielen_mit_zeitplan(admin, verbunden, ap):
    response = install(admin, "crm.lead_ohne_kontakt")
    assert response.status_code == 200, response.content
    flow = ap.flows["f1"]
    assert flow["status"] == "ENABLED" and flow["version"]["displayName"] == "WebSuite: Lead 14 Tage ohne Kontakt – Erinnerung"
    get = find_step(flow, "step_1")["settings"]["input"]
    assert get["url"] == "http://testserver/api/db/crm_organizations"
    assert get["headers"] == {"Authorization": "Bearer {{connections.websuite.secret_text}}"}

    # Der Zugang zur WebSuite: ein Schluessel, verschluesselt als Verbindung in Activepieces.
    secret = ap.connections["websuite"]["value"]["secret_text"]
    assert ApiKey.objects.get().prefix == secret[:10] == ActivepiecesSettings.load().key_prefix

    [automation] = automations(admin)
    assert automation["remote_id"] == "f1" and automation["active"] and automation["webhook"] is None
    assert automation["edit_url"] == f"{AP}/flows/f1"

    # Ein zweiter Flow nutzt denselben Zugang.
    assert install(admin, "crm.lead_gewonnen").status_code == 200
    assert ApiKey.objects.count() == 1
    # Seit CRM 0.7 (Stufe 2): der Statuswechsel der Organisation; die Erinnerung ohne Lead.
    assert Webhook.objects.get().events == ["crm.organization.status_changed"]
    note = find_step(flow, "step_3")["settings"]["input"]["body"]["data"]
    assert note["organization_id"] == "{{step_2.item.id}}" and "lead_id" not in note


def test_fehlt_smtp_bleibt_er_aus(admin, verbunden, ap, django_capture_on_commit_callbacks):
    response = install(admin, "crm.neuer_lead_begruessen")
    assert response.status_code == 200, response.content
    [automation] = response.json()["automations"]
    assert automation["active"] is False
    assert "„smtp“" in automation["problem"] and "Begrüßung senden" in automation["problem"]
    assert ap.flows["f1"]["status"] == "DISABLED"
    hook = Webhook.objects.get()
    assert hook.url == f"{AP}/api/v1/webhooks/f1" and hook.enabled is False
    assert hook.module == "automationen.activepieces"

    url = f"/api/automationen/installed/{automation['id']}"
    still = post(admin, url, {"active": True}, "put")
    assert still.status_code == 502 and "schaltet den Flow nicht ein" in still.json()["detail"]

    # Der Kunde legt in Activepieces eine SMTP-Verbindung an und waehlt sie im Schritt.
    ap.connections["k7"] = {}
    find_step(ap.flows["f1"], "step_2")["settings"]["input"]["auth"] = "{{connections['k7']}}"
    [automation] = post(admin, url, {"active": True}, "put").json()["automations"]
    assert automation["active"] is True and automation["problem"] == ""
    assert ap.flows["f1"]["status"] == "ENABLED" and Webhook.objects.get().enabled is True

    # Eine neue Organisation geht an den Webhook in Activepieces (seit CRM 0.9, Vorlage 1.1.0) - das Alias
    # `crm.lead.created` nicht (sonst doppelt).
    assert hook.events == ["crm.organization.created"] and automation["version"] == "1.1.0"
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.created", {"id": "1", "name": "Neu", "contact_name": "Ina",
                                                 "contact_email": "ina@x.de"})
        events.emit("crm.lead.created", {"id": "1", "title": "Neu"})
    assert WebhookDelivery.objects.get(event="crm.organization.created").webhook == hook
    assert not WebhookDelivery.objects.filter(event="crm.lead.created").exists()

    # Activepieces abschalten: kein Versand mehr dorthin.
    assert admin.post("/api/modules/automationen/extensions/activepieces/disable", data="{}",
                      content_type="application/json").status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.created", {"id": "2", "name": "Noch eine"})
    assert WebhookDelivery.objects.filter(event="crm.organization.created").count() == 1


def test_schalten_und_entfernen(admin, verbunden, ap):
    install(admin, "crm.lead_ohne_kontakt")
    [automation] = automations(admin)
    url = f"/api/automationen/installed/{automation['id']}"

    post(admin, url, {"active": False}, "put")
    assert ap.flows["f1"]["status"] == "DISABLED"
    # Wieder ein: veroeffentlicht ist er schon - nur einschalten, nichts neu veroeffentlichen.
    published = sum(1 for _, _, b in ap.calls if b and b.get("type") == "LOCK_AND_PUBLISH")
    post(admin, url, {"active": True}, "put")
    assert ap.flows["f1"]["status"] == "ENABLED"
    assert sum(1 for _, _, b in ap.calls if b and b.get("type") == "LOCK_AND_PUBLISH") == published

    assert admin.delete(url).status_code == 200
    assert ap.flows == {} and automations(admin) == []


def test_in_activepieces_schon_geloescht(admin, verbunden, ap):
    install(admin, "crm.lead_ohne_kontakt")
    ap.flows.clear()
    [automation] = automations(admin)
    assert admin.delete(f"/api/automationen/installed/{automation['id']}").status_code == 200


def test_falsches_passwort(admin, verbunden, ap):
    verbunden.secret = "falsch"
    verbunden.save()
    response = install(admin, "crm.lead_ohne_kontakt")
    assert response.status_code == 502 and "E-Mail oder Passwort" in response.json()["detail"]
    assert admin.post(f"/api/connections/{verbunden.id}/test").json()["ok"] is False


def test_verbindung_wechseln_widerruft_den_schluessel(admin, verbunden, ap):
    install(admin, "crm.lead_ohne_kontakt")
    key = ApiKey.objects.get()
    other = Connection.objects.create(kind="activepieces", label="zweites", url="https://ap2.example.org", secret="x",
                                      options={"username": "a@example.org"})
    data = post(admin, "/api/automationen/activepieces/settings", {"connection_id": str(other.id)}, "put").json()
    assert data["url"] == "https://ap2.example.org" and data["has_credential"] is False
    key.refresh_from_db()
    assert key.revoked_at is not None
    assert post(admin, "/api/automationen/activepieces/settings", {"connection_id": "falsch"}, "put").status_code == 400


def test_widerrufener_schluessel_wird_ersetzt(admin, verbunden, ap):
    from django.utils import timezone

    install(admin, "crm.lead_ohne_kontakt")
    ApiKey.objects.update(revoked_at=timezone.now())
    install(admin, "crm.lead_gewonnen")
    fresh = ApiKey.objects.get(revoked_at__isnull=True)
    assert ap.connections["websuite"]["value"]["secret_text"][:10] == fresh.prefix


def test_laeufe(admin, verbunden, ap):
    install(admin, "crm.lead_ohne_kontakt")
    ap.runs["f1"] = [
        {"id": "r2", "status": "FAILED", "startTime": "2026-10-21T10:00:00Z", "finishTime": "2026-10-21T10:00:01Z"},
        {"id": "r1", "status": "SUCCEEDED", "startTime": "2026-10-20T10:00:00Z", "finishTime": "2026-10-20T10:00:01Z"},
    ]
    [automation] = automations(admin)
    runs = admin.get(f"/api/automationen/installed/{automation['id']}/runs").json()
    assert [r["status"] for r in runs["runs"]] == ["error", "success"]
    assert runs["runs"][0]["url"] == f"{AP}/runs/r2"


def test_alte_sitzung_spielt_nichts_ein(admin, verbunden, ap):
    from core.backend.accounts.reauth import SESSION_KEY

    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    response = install(admin, "crm.lead_ohne_kontakt")
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert ap.flows == {} and not ApiKey.objects.exists() and ap.connections == {}


# --- Updates -------------------------------------------------------------------------


@pytest.fixture
def neue_fassung(tmp_path):
    """Die Vorlagen mit einer neuen Fassung von `crm.lead_gewonnen` (1.2.0, anderer Betreff)."""
    from . import provider

    folder = tmp_path / "vorlagen"
    shutil.copytree(provider.TEMPLATES, folder)
    meta = folder / "crm" / "lead_gewonnen" / "vorlage.json"
    meta.write_text(meta.read_text(encoding="utf-8").replace('"1.1.0"', '"1.2.0"'), encoding="utf-8")
    flow = folder / "crm" / "lead_gewonnen" / "flow.json"
    flow.write_text(flow.read_text(encoding="utf-8").replace("Neuer Kunde:", "Gewonnen:"), encoding="utf-8")
    yield folder
    object.__setattr__(provider.PROVIDER, "templates", provider.TEMPLATES)


def mail_step(flow: dict) -> dict:
    return find_step(flow, "step_2")["settings"]["input"]


def eingerichtet(ap, admin):
    """`crm.lead_gewonnen` 1.1.0 eingespielt, SMTP gewaehlt, eingeschaltet."""
    install(admin, "crm.lead_gewonnen")
    ap.connections["k7"] = {}
    mail_step(ap.flows["f1"])["auth"] = "{{connections['k7']}}"
    [automation] = automations(admin)
    post(admin, f"/api/automationen/installed/{automation['id']}", {"active": True}, "put")
    return automation


def test_unveraendert_wird_ersetzt(admin, verbunden, ap, neue_fassung):
    from . import provider

    automation = eingerichtet(ap, admin)
    object.__setattr__(provider.PROVIDER, "templates", neue_fassung)
    [automation] = automations(admin)
    assert automation["update_available"] is True and automation["latest_version"] == "1.2.0"

    data = admin.post(f"/api/automationen/installed/{automation['id']}/update").json()
    assert data["mode"] == "replaced"
    [after] = data["automations"]
    assert after["remote_id"] == "f1" and after["version"] == "1.2.0" and after["active"] is True
    assert mail_step(ap.flows["f1"])["subject"].startswith("Gewonnen:")
    assert mail_step(ap.flows["f1"])["auth"] == "{{connections['k7']}}"  # Verbindung uebernommen
    assert ap.flows["f1"]["version"]["state"] == "LOCKED"  # die neue Fassung ist veroeffentlicht
    assert Webhook.objects.get().url == f"{AP}/api/v1/webhooks/f1"


def test_veraendert_bleibt_die_alte_stehen(admin, verbunden, ap, neue_fassung):
    from . import provider

    eingerichtet(ap, admin)
    mail_step(ap.flows["f1"])["to"] = ["vertrieb@firma.de"]  # jemand aendert den Flow in Activepieces
    object.__setattr__(provider.PROVIDER, "templates", neue_fassung)
    [automation] = automations(admin)

    data = admin.post(f"/api/automationen/installed/{automation['id']}/update").json()
    assert data["mode"] == "copied"
    [after] = data["automations"]
    assert after["remote_id"] == "f2" and after["active"] is True
    old, new = ap.flows["f1"], ap.flows["f2"]
    assert old["status"] == "DISABLED" and old["version"]["displayName"].endswith("(alte Fassung)")
    assert mail_step(old)["to"] == ["vertrieb@firma.de"]
    assert mail_step(new)["subject"].startswith("Gewonnen:") and mail_step(new)["auth"] == "{{connections['k7']}}"
    assert Webhook.objects.get().url == f"{AP}/api/v1/webhooks/f2"


# --- Activepieces selbst installieren (App-Vorlage, ueber Libre Workspace) ---------------


def test_die_app_vorlagen_der_automationen(db):
    """n8n und Activepieces bringen ihre Compose-Datei mit - mit Geheimnissen und Domain als Platzhalter."""
    from pathlib import Path

    from core.backend.registry import APP_TEMPLATES

    for name in ("n8n", "activepieces"):
        template = APP_TEMPLATES[name]
        assert template.module == f"automationen.{name}" and template.subdomain == name
        text = Path(template.compose).read_text(encoding="utf-8")
        assert "__SECRET_ENCRYPTION_KEY__" in text and "${DOMAIN}" in text
        assert f'"127.0.0.1:{template.port}:' in text  # nur fuer Caddy, nicht von aussen


def test_vorlage_aus_wenn_die_erweiterung_aus_ist(admin):
    assert admin.get("/api/apps/templates/activepieces").status_code == 200
    assert admin.post("/api/modules/automationen/extensions/activepieces/disable", data="{}",
                      content_type="application/json").status_code == 200
    assert admin.get("/api/apps/templates/activepieces").status_code == 404
    assert admin.post("/api/apps/templates/activepieces/install", data="{}",
                      content_type="application/json").status_code == 404


@pytest.fixture
def auf_dem_server(monkeypatch):
    """Libre Workspace meldet ein frisch installiertes Activepieces (`app_id`)."""
    from core.backend.registry import APP_SOURCES, AppSource

    monkeypatch.setitem(APP_SOURCES, "probe", AppSource(name="probe", module="core", list=lambda request: [
        {"id": 1, "label": "Activepieces", "url": f"{AP}/", "app_id": "activepieces", "state": "running"},
        {"id": 2, "label": "Nextcloud", "url": "https://cloud.example.org", "app_id": "nextcloud"},
    ]))


def setup(client, url=AP, password="Geheim-12345"):
    return post(client, "/api/automationen/activepieces/setup",
                {"url": url, "email": "chef@example.org", "password": password})


def test_einrichten_legt_konto_und_verbindung_an(admin, ap, auf_dem_server):
    found = admin.get("/api/automationen/activepieces/found").json()["apps"]
    assert [(a["url"], a["connected"]) for a in found] == [(AP, False)]

    signups = []
    original = ap.__call__

    def fake(request):
        if request.url.path == "/api/v1/authentication/sign-up":
            signups.append(json.loads(request.content))
            return httpx.Response(200, json={"token": "jwt", "projectId": PROJECT})
        return original(request)

    from core.backend.outbound import client as client_module

    client_module._transport = httpx.MockTransport(fake)
    response = setup(admin)
    assert response.status_code == 200, response.content
    assert signups[0]["email"] == "chef@example.org" and signups[0]["password"] == "Geheim-12345"
    connection = Connection.objects.get(kind="activepieces")
    assert connection.url == AP and connection.options == {"username": "chef@example.org"}
    assert ActivepiecesSettings.load().connection_id == str(connection.id) == response.json()["connection_id"]
    assert admin.get("/api/automationen/activepieces/found").json()["apps"][0]["connected"] is True
    assert setup(admin).status_code == 404  # schon verbunden


def test_einrichten_nur_fuer_gefundene_adressen(admin, ap, auf_dem_server):
    """Sonst liesse sich die WebSuite an beliebige Adressen schicken (SSRF)."""
    assert setup(admin, url="http://169.254.169.254").status_code == 404
    assert setup(admin, password="kurz").status_code == 400
    assert not Connection.objects.exists()


def test_einrichten_mit_vorhandenem_konto(admin, ap, auf_dem_server):
    # Das nachgebaute Activepieces kennt `sign-up` nicht - wie ein echtes mit schon einem Konto (403).
    from core.backend.outbound import client as client_module

    original = ap.__call__
    client_module._transport = httpx.MockTransport(
        lambda r: httpx.Response(403, json={"code": "SIGN_UP_DISABLED"}) if r.url.path.endswith("/sign-up") else original(r))
    response = setup(admin)
    assert response.status_code == 409 and "schon ein Konto" in response.json()["detail"]
    assert not Connection.objects.exists()
