"""Automationen mit n8n: einspielen, schalten, entfernen - gegen ein nachgebautes n8n."""

import json
import shutil

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.outbound import client as client_module
from core.backend.platform import events
from core.backend.platform.models import ApiKey, Connection, Webhook, WebhookDelivery

from .models import N8nSettings

N8N = "https://n8n.example.org"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


class FakeN8n:
    """Antwortet wie die REST-API von n8n; `fail_activate` laesst das Einschalten scheitern."""

    def __init__(self):
        self.calls = []
        self.workflows = {}
        self.credentials = 0
        self.fail_activate = False
        #: Wie n8n 2.x: das erste Loeschen nach dem Ausschalten antwortet 409.
        self.unpublishing = set()
        #: Laeufe je Workflow, wie `GET /executions` sie liefert.
        self.executions = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path, method = request.url.path, request.method
        body = json.loads(request.content) if request.content else None
        self.calls.append((method, path, body))
        if request.headers.get("X-N8N-API-KEY") != "n8n-key":
            return httpx.Response(401, json={"message": "unauthorized"})
        if path == "/api/v1/workflows" and method == "GET":
            return httpx.Response(200, json={"data": list(self.workflows.values())})
        if path == "/api/v1/workflows" and method == "POST":
            if set(body) - {"name", "nodes", "connections", "settings"}:
                return httpx.Response(400, json={"message": "request/body must NOT have additional properties"})
            wid = f"w{len(self.workflows) + 1}"
            self.workflows[wid] = {**body, "id": wid, "active": False}
            return httpx.Response(200, json=self.workflows[wid])
        if path == "/api/v1/executions" and method == "GET":
            runs = self.executions.get(request.url.params.get("workflowId"), [])
            return httpx.Response(200, json={"data": runs[: int(request.url.params.get("limit", 20))]})
        if path == "/api/v1/credentials" and method == "POST":
            self.credentials += 1
            return httpx.Response(200, json={"id": f"c{self.credentials}", "name": body["name"], "type": body["type"]})
        parts = path.split("/")
        if len(parts) >= 5 and parts[3] == "workflows":
            wid = parts[4]
            if wid not in self.workflows:
                return httpx.Response(404, json={"message": "Not Found"})
            if method == "GET" and len(parts) == 5:
                return httpx.Response(200, json=self.workflows[wid])
            if method == "PUT" and len(parts) == 5:
                if set(body) - {"name", "nodes", "connections", "settings"}:
                    return httpx.Response(400, json={"message": "request/body must NOT have additional properties"})
                self.workflows[wid].update(body)
                return httpx.Response(200, json=self.workflows[wid])
            if method == "DELETE":
                if self.workflows[wid]["active"]:  # wie n8n 2.x
                    return httpx.Response(400, json={"message": "Cannot delete a published workflow. Unpublish it first."})
                if wid in self.unpublishing:
                    self.unpublishing.discard(wid)
                    return httpx.Response(409, json={"message": "Workflow is still being unpublished."})
                return httpx.Response(200, json=self.workflows.pop(wid))
            if parts[-1] == "activate":
                if self.fail_activate:
                    return httpx.Response(400, json={"message": "Cannot publish workflow: 1 node have configuration "
                                                                "issues: Missing required credential: smtp"})
                self.workflows[wid]["active"] = True
                return httpx.Response(200, json=self.workflows[wid])
            if parts[-1] == "deactivate":
                if self.workflows[wid]["active"]:
                    self.unpublishing.add(wid)
                self.workflows[wid]["active"] = False
                return httpx.Response(200, json=self.workflows[wid])
        return httpx.Response(404, json={"message": "Not Found"})


@pytest.fixture
def n8n(monkeypatch):
    from . import client as n8n_client

    fake = FakeN8n()
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(fake))
    monkeypatch.setattr(n8n_client, "DELETE_PAUSES", (0, 0))
    return fake


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


@pytest.fixture
def verbunden(db):
    connection = Connection.objects.create(kind="n8n", label="n8n", url=N8N, secret="n8n-key")
    settings = N8nSettings.load()
    settings.connection_id = str(connection.id)
    settings.save()
    return connection


def post(client, path, body=None, method="post"):
    return getattr(client, method)(path, data=json.dumps(body or {}), content_type="application/json")


def install(client, template):
    return post(client, "/api/automationen/installed", {"provider": "n8n", "template": template})


def automations(client) -> list[dict]:
    return client.get("/api/automationen").json()["automations"]


def test_katalog_und_noch_nicht_verbunden(admin):
    data = admin.get("/api/automationen").json()
    assert {"name": "n8n", "label": "automationen.n8n.label", "ready": False} in data["providers"]
    assert {t["id"] for t in data["catalog"] if t["provider"] == "n8n"} >= {"crm.neuer_lead_begruessen", "crm.lead_gewonnen",
                                                  "crm.lead_ohne_kontakt"}
    assert install(admin, "crm.neuer_lead_begruessen").status_code == 409


def test_nur_fuer_admins(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/automationen").status_code == 403


def test_einspielen_mit_ereignis(admin, verbunden, n8n, django_capture_on_commit_callbacks):
    response = install(admin, "crm.neuer_lead_begruessen")
    assert response.status_code == 200, response.content

    workflow = n8n.workflows["w1"]
    assert workflow["active"] is True
    assert workflow["name"] == "WebSuite: Neuen Lead begrüßen"
    assert "__" not in json.dumps(workflow)  # alle Platzhalter ersetzt
    path = workflow["nodes"][0]["parameters"]["path"]

    [automation] = automations(admin)
    assert automation["remote_id"] == "w1" and automation["version"] == "1.1.0"
    hook = Webhook.objects.get(pk=automation["webhook"]["id"])
    assert hook.url == f"{N8N}/webhook/{path}"
    # Das Abonnement gehört der Erweiterung - schaltet man n8n ab, ruht es (siehe unten).
    # Seit CRM 0.9 (Vorlage 1.1.0): die neue Organisation, nicht mehr der Lead.
    assert hook.events == ["crm.organization.created"] and hook.module == "automationen.n8n"

    # Der Zugang zur WebSuite: ein Schluessel, als Anmeldung in n8n hinterlegt.
    credential = next(body for method, p, body in n8n.calls if p == "/api/v1/credentials")
    secret = credential["data"]["value"].removeprefix("Bearer ")
    assert ApiKey.objects.get().prefix == secret[:10]
    # Der Schluessel gehoert dem Dienstkonto „Automationen“ (Core 1.3.8), nicht dem Administrator.
    key = ApiKey.objects.select_related("user").get()
    assert key.user.username == "dienst-automationen" and key.user.service_account.label == "Automationen"
    assert not key.user.is_staff and not key.user.has_usable_password()
    # n8n kommt mit dem Schluessel herein - als Dienstkonto, mit dem CRM, das die Vorlage braucht.
    from django.test import Client

    assert Client().get("/api/db/crm_organizations", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 200

    entry = response.json()["automations"][0]
    assert entry["edit_url"] == f"{N8N}/workflow/w1"
    assert next(t for t in response.json()["catalog"]
                if t["provider"] == "n8n" and t["id"] == "crm.neuer_lead_begruessen")["installed"]

    # Eine neue Organisation geht an den Webhook in n8n - das Alias `crm.lead.created` nicht (sonst doppelt).
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.created", {"id": "1", "name": "Neu", "contact_name": "Ina",
                                                 "contact_email": "ina@x.de"})
        events.emit("crm.lead.created", {"id": "1", "title": "Neu"})
    assert WebhookDelivery.objects.get(event="crm.organization.created").webhook == hook
    assert not WebhookDelivery.objects.filter(event="crm.lead.created").exists()

    # n8n in den Einstellungen der Automationen abschalten: kein Versand mehr dorthin.
    assert admin.post("/api/modules/automationen/extensions/n8n/disable", data="{}",
                      content_type="application/json").status_code == 200
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.created", {"id": "2", "name": "Noch eine"})
    assert WebhookDelivery.objects.filter(event="crm.organization.created").count() == 1


def test_zugang_nur_einmal_und_websuite_adresse(admin, verbunden, n8n):
    assert install(admin, "crm.neuer_lead_begruessen").status_code == 200
    assert install(admin, "crm.lead_ohne_kontakt").status_code == 200
    assert n8n.credentials == 1 and ApiKey.objects.count() == 1

    nodes = n8n.workflows["w2"]["nodes"]
    assert nodes[1]["parameters"]["url"] == "http://testserver/api/db/crm_organizations"
    # Die Erinnerung haengt an der Organisation - ohne Lead.
    body = nodes[2]["parameters"]["jsonBody"]
    assert "organization_id: $json.id" in body and "lead_id" not in body
    assert nodes[1]["credentials"]["httpHeaderAuth"] == {"id": "c1", "name": "WebSuite"}
    zeitplan = next(a for a in automations(admin) if a["template"] == "crm.lead_ohne_kontakt")
    assert zeitplan["webhook"] is None  # Zeitplan, kein Abonnement
    assert install(admin, "crm.lead_ohne_kontakt").status_code == 409  # nicht zweimal


def test_fehlt_ein_zugang_bleibt_sie_aus(admin, verbunden, n8n):
    """n8n 2.x schaltet einen Workflow ohne SMTP-Zugang nicht ein - er bleibt aus, mit Grund."""
    n8n.fail_activate = True
    response = install(admin, "crm.lead_gewonnen")
    assert response.status_code == 200, response.content
    [automation] = response.json()["automations"]
    assert automation["active"] is False and "Missing required credential" in automation["problem"]
    assert n8n.workflows["w1"]["active"] is False
    assert Webhook.objects.get().enabled is False  # nichts sammelt sich an
    # Seit CRM 0.7 (Stufe 2): der Statuswechsel der Organisation, nicht mehr der des Leads.
    assert Webhook.objects.get().events == ["crm.organization.status_changed"]

    url = f"/api/automationen/installed/{automation['id']}"
    still = post(admin, url, {"active": True}, "put")
    assert still.status_code == 502 and "schaltet den Workflow nicht ein" in still.json()["detail"]

    n8n.fail_activate = False  # der Kunde hat den Zugang in n8n eingetragen
    [automation] = post(admin, url, {"active": True}, "put").json()["automations"]
    assert automation["active"] is True and automation["problem"] == ""
    assert n8n.workflows["w1"]["active"] is True and Webhook.objects.get().enabled is True


def test_schalten_und_entfernen(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    [automation] = automations(admin)
    url = f"/api/automationen/installed/{automation['id']}"

    data = post(admin, url, {"active": False}, "put").json()
    assert n8n.workflows["w1"]["active"] is False
    assert data["automations"][0]["active"] is False
    assert Webhook.objects.get(pk=automation["webhook"]["id"]).enabled is False

    post(admin, url, {"active": True}, "put")
    assert n8n.workflows["w1"]["active"] is True and Webhook.objects.get().enabled is True

    assert admin.delete(url).status_code == 200
    assert n8n.workflows == {} and not Webhook.objects.exists() and automations(admin) == []


def test_in_n8n_schon_geloescht(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    n8n.workflows.clear()
    [automation] = automations(admin)
    assert admin.delete(f"/api/automationen/installed/{automation['id']}").status_code == 200


def test_verbindung_pruefen_und_wechseln(admin, verbunden, n8n):
    assert admin.post(f"/api/connections/{verbunden.id}/test").json()["ok"] is True
    settings = N8nSettings.load()
    settings.credential_id = "c9"
    settings.save()
    other = Connection.objects.create(kind="n8n", label="zweites", url="https://n8n2.example.org", secret="x")
    data = post(admin, "/api/automationen/n8n/settings", {"connection_id": str(other.id)}, "put").json()
    assert data["url"] == "https://n8n2.example.org" and data["has_credential"] is False
    assert post(admin, "/api/automationen/n8n/settings", {"connection_id": "falsch"}, "put").status_code == 400



# --- 0.2: Updates und Laeufe -------------------------------------------------------


@pytest.fixture
def neue_fassung(tmp_path):
    """Die Vorlagen mit einer neuen Fassung von `crm.lead_gewonnen` (1.2.0, anderer Betreff)."""
    from . import provider

    folder = tmp_path / "vorlagen"
    shutil.copytree(provider.TEMPLATES, folder)
    meta = folder / "crm" / "lead_gewonnen" / "vorlage.json"
    meta.write_text(meta.read_text(encoding="utf-8").replace('"1.1.0"', '"1.2.0"'), encoding="utf-8")
    flow = folder / "crm" / "lead_gewonnen" / "workflow.json"
    flow.write_text(flow.read_text(encoding="utf-8").replace("Neuer Kunde:", "Gewonnen:"), encoding="utf-8")
    original = provider.PROVIDER.templates
    object.__setattr__(provider.PROVIDER, "templates", folder)
    yield folder
    object.__setattr__(provider.PROVIDER, "templates", original)


def subject(workflow: dict) -> str:
    return next(n for n in workflow["nodes"] if n["type"] == "n8n-nodes-base.emailSend")["parameters"]["subject"]


def test_kein_update_ohne_neue_fassung(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    [automation] = automations(admin)
    assert automation["update_available"] is False
    assert admin.post(f"/api/automationen/installed/{automation['id']}/update").status_code == 409


def test_unveraendert_wird_ersetzt(admin, verbunden, n8n, neue_fassung):
    from . import provider

    object.__setattr__(provider.PROVIDER, "templates", provider.TEMPLATES)  # eingespielt wird 1.1.0
    install(admin, "crm.lead_gewonnen")
    object.__setattr__(provider.PROVIDER, "templates", neue_fassung)
    path = n8n.workflows["w1"]["nodes"][0]["parameters"]["path"]
    # Der Kunde traegt in n8n den Mail-Zugang ein - das ist Einrichtung, keine Aenderung.
    smtp = {"smtp": {"id": "s1", "name": "Mailpit"}}
    next(n for n in n8n.workflows["w1"]["nodes"] if n["type"] == "n8n-nodes-base.emailSend")["credentials"] = smtp

    [automation] = automations(admin)
    assert automation["update_available"] is True and automation["latest_version"] == "1.2.0"
    data = admin.post(f"/api/automationen/installed/{automation['id']}/update").json()

    assert data["mode"] == "replaced"
    [after] = data["automations"]
    assert after["remote_id"] == "w1" and after["version"] == "1.2.0" and after["active"] is True
    assert subject(n8n.workflows["w1"]).startswith("=Gewonnen:")
    mail = next(n for n in n8n.workflows["w1"]["nodes"] if n["type"] == "n8n-nodes-base.emailSend")
    assert mail["credentials"] == smtp  # Zugang uebernommen
    assert n8n.workflows["w1"]["nodes"][0]["parameters"]["path"] == path  # derselbe Webhook
    assert Webhook.objects.get().url.endswith(path)


def test_veraendert_bleibt_die_alte_stehen(admin, verbunden, n8n, neue_fassung):
    # Eingespielt wird noch 1.1.0 - dafuer die neue Fassung kurz verstecken.
    from . import provider

    object.__setattr__(provider.PROVIDER, "templates", provider.TEMPLATES)
    install(admin, "crm.lead_gewonnen")
    object.__setattr__(provider.PROVIDER, "templates", neue_fassung)
    # Jemand aendert den Workflow in n8n.
    mail = next(n for n in n8n.workflows["w1"]["nodes"] if n["type"] == "n8n-nodes-base.emailSend")
    mail["parameters"]["toEmail"] = "vertrieb@firma.de"
    mail["credentials"] = {"smtp": {"id": "s1", "name": "Mailpit"}}
    old_path = n8n.workflows["w1"]["nodes"][0]["parameters"]["path"]

    [automation] = automations(admin)
    data = admin.post(f"/api/automationen/installed/{automation['id']}/update").json()
    assert data["mode"] == "copied"
    [after] = data["automations"]
    assert after["remote_id"] == "w2" and after["version"] == "1.2.0"
    # Die alte Fassung: ausgeschaltet, als solche benannt, Aenderung erhalten.
    assert n8n.workflows["w1"]["active"] is False
    assert n8n.workflows["w1"]["name"].endswith("(alte Fassung)")
    assert "vertrieb@firma.de" in json.dumps(n8n.workflows["w1"])
    # Die neue: eingeschaltet, mit eigenem Webhook - dorthin gehen jetzt die Ereignisse.
    assert n8n.workflows["w2"]["active"] is True and subject(n8n.workflows["w2"]).startswith("=Gewonnen:")
    new_mail = next(n for n in n8n.workflows["w2"]["nodes"] if n["type"] == "n8n-nodes-base.emailSend")
    assert new_mail["credentials"] == {"smtp": {"id": "s1", "name": "Mailpit"}}  # Zugang uebernommen
    assert "vertrieb@firma.de" not in json.dumps(n8n.workflows["w2"])  # die Aenderung bleibt in der alten
    new_path = n8n.workflows["w2"]["nodes"][0]["parameters"]["path"]
    assert new_path != old_path and Webhook.objects.get().url.endswith(new_path)


def test_laeufe(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    n8n.executions["w1"] = [
        {"id": 12, "status": "error", "startedAt": "2026-10-21T10:00:00Z", "stoppedAt": "2026-10-21T10:00:01Z"},
        {"id": 11, "status": "success", "startedAt": "2026-10-20T10:00:00Z", "stoppedAt": "2026-10-20T10:00:01Z"},
    ]
    [automation] = automations(admin)
    runs = admin.get(f"/api/automationen/installed/{automation['id']}/runs").json()
    assert [r["status"] for r in runs["runs"]] == ["error", "success"]
    assert runs["runs"][0]["url"] == f"{N8N}/workflow/w1/executions/12"
    last = admin.get("/api/automationen/runs").json()[str(automation["id"])]
    assert last["run"]["id"] == "12" and last["error"] == ""



def test_update_nur_frisch_angemeldet_und_nur_admins(admin, verbunden, n8n, neue_fassung):
    """Ein Update ersetzt den Workflow und stellt einen Schluessel aus - nur frisch angemeldet, nur Admins."""
    from core.backend.accounts.reauth import SESSION_KEY

    from . import provider

    object.__setattr__(provider.PROVIDER, "templates", provider.TEMPLATES)
    install(admin, "crm.lead_gewonnen")
    object.__setattr__(provider.PROVIDER, "templates", neue_fassung)
    aid = automations(admin)[0]["id"]
    vorher, schluessel = json.dumps(n8n.workflows), ApiKey.objects.count()

    get_user_model().objects.create_user("anna", password="geheim123")
    anna = Client()
    assert anna.login(username="anna", password="geheim123")
    assert anna.post(f"/api/automationen/installed/{aid}/update").status_code == 403

    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    response = admin.post(f"/api/automationen/installed/{aid}/update")
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    # Nichts geaendert: weder in n8n noch hier.
    assert json.dumps(n8n.workflows) == vorher and ApiKey.objects.count() == schluessel
    assert automations(admin)[0]["version"] == "1.1.0"


def test_update_einer_unbekannten_automation(admin, verbunden, n8n):
    response = admin.post("/api/automationen/installed/999/update")
    assert response.status_code == 404 and not n8n.calls


def test_laeufe_grenze_und_fehler(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    n8n.executions["w1"] = [{"id": i, "status": "success", "startedAt": "2026-10-21T10:00:00Z",
                             "stoppedAt": "2026-10-21T10:00:01Z"} for i in range(60, 0, -1)]
    aid = automations(admin)[0]["id"]
    assert len(admin.get(f"/api/automationen/installed/{aid}/runs").json()["runs"]) == 10
    assert len(admin.get(f"/api/automationen/installed/{aid}/runs?limit=999").json()["runs"]) == 50
    assert len(admin.get(f"/api/automationen/installed/{aid}/runs?limit=0").json()["runs"]) == 1

    # Antwortet n8n nicht wie erwartet, steht der Fehler dabei - die Seite bricht nicht.
    verbunden.secret = "falsch"
    verbunden.save()
    data = admin.get(f"/api/automationen/installed/{aid}/runs").json()
    assert data["runs"] == [] and data["error"]


def test_laeufe_nur_fuer_admins(admin, verbunden, n8n):
    install(admin, "crm.lead_gewonnen")
    n8n.executions["w1"] = [{"id": 1, "status": "success", "startedAt": "2026-10-21T10:00:00Z"}]
    aid = automations(admin)[0]["id"]
    get_user_model().objects.create_user("anna", password="geheim123")
    anna = Client()
    assert anna.login(username="anna", password="geheim123")
    abrufe = len(n8n.calls)
    assert anna.get(f"/api/automationen/installed/{aid}/runs").status_code == 403
    assert Client().get(f"/api/automationen/installed/{aid}/runs").status_code == 401
    assert len(n8n.calls) == abrufe  # n8n wird gar nicht erst gefragt
    assert admin.get("/api/automationen/installed/999/runs").status_code == 404


# --- n8n auf diesem Server (Libre Workspace) --------------------------------------------


def test_n8n_auf_dem_server_finden(admin, monkeypatch, verbunden):
    from core.backend.registry import APP_SOURCES, AppSource

    monkeypatch.setitem(APP_SOURCES, "probe", AppSource(name="probe", module="core", list=lambda request: [
        {"id": 1, "label": "Automatisierung", "url": "https://flows.example.org/", "app_id": "n8n", "state": "running"},
        {"id": 2, "label": "Nextcloud", "url": "https://cloud.example.org", "app_id": "nextcloud"},
        {"id": 3, "label": "n8n (eigene App)", "url": N8N},
    ]))
    apps = admin.get("/api/automationen/n8n/found").json()["apps"]
    assert [(a["url"], a["state"], a["connected"]) for a in apps] == [
        ("https://flows.example.org", "running", False), (N8N, "", True)]


def test_wechsel_widerruft_den_schluessel(admin, verbunden, n8n):
    install(admin, "crm.lead_ohne_kontakt")
    key = ApiKey.objects.get()
    assert key.revoked_at is None and N8nSettings.load().key_prefix == key.prefix
    other = Connection.objects.create(kind="n8n", label="zweites", url="https://n8n2.example.org", secret="x")
    post(admin, "/api/automationen/n8n/settings", {"connection_id": str(other.id)}, "put")
    key.refresh_from_db()
    assert key.revoked_at is not None and N8nSettings.load().key_prefix == ""


def test_alte_sitzung_spielt_nichts_ein(admin, verbunden, n8n):
    """Hinzufuegen stellt einen Schluessel aus und abonniert - nur frisch angemeldet (Review w3, F5)."""
    from core.backend.accounts.reauth import SESSION_KEY

    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    response = install(admin, "crm.lead_gewonnen")
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert n8n.workflows == {} and not ApiKey.objects.exists()


# --- Ein frisch installiertes n8n einrichten (App-Vorlage ueber Libre Workspace) ----------


@pytest.fixture
def frisches_n8n(monkeypatch):
    """Libre Workspace meldet n8n; das n8n hat noch keinen Besitzer (`/rest/owner/setup` offen)."""
    from core.backend.registry import APP_SOURCES, AppSource

    monkeypatch.setitem(APP_SOURCES, "probe", AppSource(name="probe", module="core", list=lambda request: [
        {"id": 1, "label": "n8n", "url": f"{N8N}/", "app_id": "n8n", "state": "running"}]))
    seen = {"owner": None, "key": None, "has_owner": False}

    def fake(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        if request.url.path == "/rest/owner/setup":
            if seen["has_owner"]:
                return httpx.Response(400, json={"message": "Instance owner already setup"})
            seen["owner"] = body
            return httpx.Response(200, json={"data": {"email": body["email"]}},
                                  headers={"set-cookie": "n8n-auth=sitzung; Path=/; HttpOnly; Secure"})
        if request.url.path == "/rest/api-keys":
            if request.headers.get("cookie") != "n8n-auth=sitzung":
                return httpx.Response(401, json={"message": "Unauthorized"})
            seen["key"] = body
            return httpx.Response(200, json={"data": {"rawApiKey": "n8n-key", "label": body["label"]}})
        return httpx.Response(404)

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(fake))
    return seen


def setup(client, password="Geheim-12345"):
    return post(client, "/api/automationen/n8n/setup", {"url": N8N, "email": "chef@example.org", "password": password})


def test_einrichten_legt_besitzer_und_schluessel_an(admin, frisches_n8n):
    response = setup(admin)
    assert response.status_code == 200, response.content
    assert frisches_n8n["owner"]["email"] == "chef@example.org"
    assert "workflow:activate" in frisches_n8n["key"]["scopes"] and frisches_n8n["key"]["expiresAt"] is None
    connection = Connection.objects.get(kind="n8n")
    assert connection.url == N8N and connection.secret == "n8n-key"
    assert N8nSettings.load().connection_id == str(connection.id)
    assert setup(admin).status_code == 404  # jetzt verbunden - nicht noch einmal


def test_einrichten_mit_vorhandenem_besitzer(admin, frisches_n8n):
    frisches_n8n["has_owner"] = True
    response = setup(admin)
    assert response.status_code == 409 and "schon einen Besitzer" in response.json()["detail"]
    assert not Connection.objects.exists()


def test_einrichten_nur_frisch_angemeldet(admin, frisches_n8n):
    from core.backend.accounts.reauth import SESSION_KEY

    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    assert setup(admin).status_code == 403 and frisches_n8n["owner"] is None
