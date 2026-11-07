"""
Automationen mit Frappe: Ausloeser (Webhooks drueben, Empfang mit Signatur), Aktionen (Werkzeuge),
Vorlagen als eigene Regeln, die Liste dessen, was in Frappe selbst laeuft, und „aus heisst aus“ -
gegen ein nachgebautes Frappe 16.
"""

import base64
import hashlib
import hmac
import json
from urllib.parse import parse_qs, unquote

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.platform import events
from core.backend.registry import EVENTS, MCP_TOOLS, SCHEDULES
from core.backend.registry.state import ModuleState, write_state
from modules.automationen.public import rule_enabled, rule_runs

from . import triggers
from .models import FrappeAutomationSettings

PASSWORD = "ein-langes-Passwort-17"
SITE = "https://frappe.example"


class FakeFrappe:
    """Frappe 16 mit ERPNext und Helpdesk - Webhooks, DocTypes, Kunden, Benachrichtigungen."""

    def __init__(self):
        self.requests: list[tuple[str, str, dict | None]] = []
        self.webhooks: dict[str, dict] = {}
        self.docs: dict[str, list[dict]] = {"Customer": [], "Comment": []}
        self.notifications = {"Rechnung faellig": {"name": "Rechnung faellig", "enabled": 1, "document_type": "Sales Invoice",
                                                   "channel": "Email", "event": "Days After"}}
        self.workflows = {"Freigabe": {"name": "Freigabe", "workflow_name": "Freigabe", "document_type": "Purchase Order",
                                       "is_active": 1}}

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != "token key:geheim":
            return httpx.Response(401, json={})
        path = unquote(request.url.path)
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        body = json.loads(request.content) if request.content else None
        self.requests.append((request.method, path, body))
        parts = path.removeprefix("/api/resource/").split("/", 1)
        doctype, name = parts[0], parts[1] if len(parts) > 1 else ""
        if not path.startswith("/api/resource/"):
            return httpx.Response(404, json={})
        if doctype == "Webhook":
            return self.webhook(request.method, name, query, body)
        if doctype == "DocType" and not name:
            return httpx.Response(200, json={"data": [
                {"name": "Sales Invoice", "module": "Accounts", "is_submittable": 1},
                {"name": "HD Ticket", "module": "Helpdesk", "is_submittable": 0},
                {"name": "Customer", "module": "Selling", "is_submittable": 0},
                {"name": "Server Script", "module": "Core", "is_submittable": 0},
            ][:int(query.get("limit_page_length", 500))]})
        if doctype == "DocType":
            fields = {"Sales Invoice": [{"fieldname": "customer_name", "label": "Kunde", "fieldtype": "Data"},
                                        {"fieldname": "grand_total", "label": "Summe", "fieldtype": "Currency"},
                                        {"fieldname": "currency", "label": "Waehrung", "fieldtype": "Link"},
                                        {"fieldname": "due_date", "label": "Faellig", "fieldtype": "Date"},
                                        {"fieldname": "items", "label": "Positionen", "fieldtype": "Table"}],
                      "HD Ticket": [{"fieldname": "subject", "label": "Betreff", "fieldtype": "Data"}],
                      "Customer": [{"fieldname": "customer_name", "label": "Name", "fieldtype": "Data", "reqd": 1}]}
            if name not in fields:
                return httpx.Response(404, json={"exc_type": "DoesNotExistError"})
            return httpx.Response(200, json={"data": {"name": name, "fields": fields[name]}})
        if doctype == "Module Def":
            return httpx.Response(200, json={"data": [{"name": "Accounts", "app_name": "erpnext"},
                                                      {"name": "Helpdesk", "app_name": "helpdesk"}]})
        if doctype == "Notification":
            if request.method == "PUT":
                self.notifications[name].update(body)
                return httpx.Response(200, json={"data": self.notifications[name]})
            return httpx.Response(200, json={"data": list(self.notifications.values()) if query.get("limit_start", "0") == "0" else []})
        if doctype == "Workflow":
            return httpx.Response(200, json={"data": list(self.workflows.values()) if query.get("limit_start", "0") == "0" else []})
        if doctype in self.docs and request.method == "POST":
            doc = {"name": f"{doctype}-{len(self.docs[doctype]) + 1}", **body}
            self.docs[doctype].append(doc)
            return httpx.Response(200, json={"data": doc})
        return httpx.Response(404, json={"exc_type": "DoesNotExistError"})

    def webhook(self, method, name, query, body):
        if method == "GET":
            if query.get("limit_start", "0") != "0":
                return httpx.Response(200, json={"data": []})
            like = json.loads(query.get("filters", "[]"))
            needle = like[0][2].strip("%") if like else ""
            return httpx.Response(200, json={"data": [w for w in self.webhooks.values() if needle in w["request_url"]]})
        if method == "POST":
            if body["name"] in self.webhooks:
                return httpx.Response(409, json={"exc_type": "DuplicateEntryError", "exception": "doppelt"})
            self.webhooks[body["name"]] = dict(body)
            return httpx.Response(200, json={"data": body})
        if method == "PUT":
            self.webhooks[name].update(body)
            return httpx.Response(200, json={"data": self.webhooks[name]})
        if method == "DELETE":
            self.webhooks.pop(name, None)
            return httpx.Response(202, json={})
        return httpx.Response(405, json={})


@pytest.fixture(autouse=True)
def leerer_zwischenspeicher():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def frappe(monkeypatch):
    fake = FakeFrappe()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def verbindung(db):
    return Connection.objects.create(kind="frappe", label="Frappe", url=SITE, secret="geheim",
                                     options={"api_key": "key", "public_url": "https://frappe.firma.test"})


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True, email="chefin@firma.test")


def angemeldet(user) -> Client:
    client = Client()
    assert client.login(username=user.get_username(), password=PASSWORD)
    return client


def signiert(secret: str, payload: dict) -> tuple[bytes, str]:
    """Wie Frappe: `frappe.as_json(data)` als Rumpf, base64(HMAC-SHA256) darueber."""
    body = json.dumps(payload, sort_keys=True, indent=1).encode()
    return body, base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()


def schicke(client: Client, token: str, event: str, body: bytes, signature: str | None):
    headers = {"HTTP_X_FRAPPE_WEBHOOK_SIGNATURE": signature} if signature is not None else {}
    return client.post(f"/api/automationen/frappe/hook/{token}/{event}", data=body, content_type="application/json",
                       **headers)


def regeln_ausfuehren() -> None:
    """Die Aufgabe des Moduls, die eingereihte Laeufe ausfuehrt - wie im Zeitplan."""
    SCHEDULES["automationen.rules"].job()


def regeln(client: Client) -> dict:
    return client.get("/api/automationen/rules").json()


def eingespielt(client: Client) -> dict:
    return next(a for a in client.get("/api/automationen").json()["automations"] if a["provider"] == "frappe")


def regel(client: Client, rule_id) -> dict:
    return next(r for r in regeln(client)["rules"] if r["id"] == int(rule_id))


KUNDE = {"name": "Muster GmbH", "display_id": "O-7", "contact_name": "Anna", "contact_email": "a@m.de",
         "status_to": "kunde"}


def ausloeser(chefin, frappe, *pairs) -> FrappeAutomationSettings:
    response = angemeldet(chefin).put("/api/automationen/frappe/settings", content_type="application/json",
                                      data={"triggers": [{"doctype": d, "event": e} for d, e in pairs]})
    assert response.status_code == 200, response.content
    return FrappeAutomationSettings.load()


RECHNUNG = {"name": "ACC-SINV-2026-00001", "doctype": "Sales Invoice", "docstatus": 1, "customer_name": "Muster GmbH",
            "grand_total": 1190.0, "owner": "x@y", "modified": "2026-10-27", "items": [{"boese": True}]}


# --- Ausloeser ---------------------------------------------------------------------------


def test_ausloeser_legt_webhooks_in_frappe_an_und_raeumt_auf(chefin, frappe, verbindung):
    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"), ("HD Ticket", "after_insert"))
    assert set(frappe.webhooks) == {"WebSuite: Sales Invoice on_submit", "WebSuite: HD Ticket after_insert"}
    hook = frappe.webhooks["WebSuite: Sales Invoice on_submit"]
    assert hook["enable_security"] == 1 and hook["webhook_secret"] == settings.secret
    assert hook["request_url"].endswith(f"/api/automationen/frappe/hook/{settings.token}/on_submit")
    # Nur einfache Felder - keine Tabellen.
    assert {row["fieldname"] for row in hook["webhook_data"]} >= {"name", "doctype", "customer_name", "grand_total"}
    assert "items" not in {row["fieldname"] for row in hook["webhook_data"]}
    assert "frappe.sales_invoice.on_submit" in EVENTS
    assert all(t["state"] == "ok" for t in settings.triggers)

    # Zweimal dasselbe: nichts doppelt. Abgewaehlt: drueben geloescht.
    ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    assert set(frappe.webhooks) == {"WebSuite: Sales Invoice on_submit"}


def test_buchen_gibt_es_nur_bei_buchbaren(chefin, frappe, verbindung):
    settings = ausloeser(chefin, frappe, ("HD Ticket", "on_submit"))
    assert settings.triggers[0]["state"] == "error" and "buchbar" in settings.triggers[0]["error"]
    assert not frappe.webhooks


def test_unbekanntes_ereignis_wird_abgelehnt(chefin, frappe, verbindung):
    response = angemeldet(chefin).put("/api/automationen/frappe/settings", content_type="application/json",
                                      data={"triggers": [{"doctype": "Sales Invoice", "event": "on_change"}]})
    assert response.status_code == 502 and not frappe.webhooks


def test_webhook_mit_richtiger_signatur_wird_ereignis(chefin, frappe, verbindung, django_capture_on_commit_callbacks):
    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    body, signature = signiert(settings.secret, RECHNUNG)
    with django_capture_on_commit_callbacks(execute=True):
        response = schicke(Client(), settings.token, "on_submit", body, signature)
    assert response.status_code == 200 and response.json()["event"] == "frappe.sales_invoice.on_submit"
    data = triggers.properties(RECHNUNG, settings.triggers[0]["fields"])
    # Nur Text und Zahlen, nichts Verschachteltes.
    assert data["id"] == "ACC-SINV-2026-00001" and data["grand_total"] == 1190.0 and "items" not in data


@pytest.mark.parametrize("signature", [None, "", "falsch", "c2lnbmF0dXI="])
def test_webhook_ohne_oder_mit_falscher_signatur_wird_abgelehnt(chefin, frappe, verbindung, signature,
                                                               django_capture_on_commit_callbacks):
    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    body, _ = signiert(settings.secret, RECHNUNG)
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        response = schicke(Client(), settings.token, "on_submit", body, signature)
    assert response.status_code == 401 and not callbacks


def test_webhook_mit_fremdem_geheimnis_oder_veraendertem_rumpf(chefin, frappe, verbindung):
    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    body, signature = signiert("ein-anderes-geheimnis", RECHNUNG)
    assert schicke(Client(), settings.token, "on_submit", body, signature).status_code == 401
    body, signature = signiert(settings.secret, RECHNUNG)
    assert schicke(Client(), settings.token, "on_submit", body.replace(b"1190", b"9999"), signature).status_code == 401


def test_webhook_falsches_token_ereignis_groesse(chefin, frappe, verbindung):
    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    body, signature = signiert(settings.secret, RECHNUNG)
    assert schicke(Client(), "falsch", "on_submit", body, signature).status_code == 404
    assert schicke(Client(), settings.token, "on_change", body, signature).status_code == 404
    # Gewaehlt ist nur on_submit - richtig signiert, aber nicht gewaehlt: kein Ereignis.
    assert schicke(Client(), settings.token, "on_cancel", body, signature).status_code == 404
    big, big_signature = signiert(settings.secret, {**RECHNUNG, "remarks": "x" * triggers.MAX_BODY})
    assert schicke(Client(), settings.token, "on_submit", big, big_signature).status_code == 413
    kein_objekt = b"[1, 2]"
    sig = base64.b64encode(hmac.new(settings.secret.encode(), kein_objekt, hashlib.sha256).digest()).decode()
    assert schicke(Client(), settings.token, "on_submit", kein_objekt, sig).status_code == 400


def test_webhook_bremse(chefin, frappe, verbindung, monkeypatch):
    from . import api

    settings = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    monkeypatch.setattr(api, "HOOK_LIMIT", 2)
    body, _ = signiert(settings.secret, RECHNUNG)
    codes = [schicke(Client(), settings.token, "on_submit", body, "falsch").status_code for _ in range(3)]
    assert codes == [401, 401, 429]


def test_geheimnis_erneuern_schreibt_webhooks_um(chefin, frappe, verbindung):
    alt = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    response = angemeldet(chefin).post("/api/automationen/frappe/secret")
    assert response.status_code == 200
    neu = FrappeAutomationSettings.load()
    assert neu.token != alt.token and neu.secret != alt.secret
    assert list(frappe.webhooks) == ["WebSuite: Sales Invoice on_submit"]
    hook = frappe.webhooks["WebSuite: Sales Invoice on_submit"]
    assert neu.token in hook["request_url"] and hook["webhook_secret"] == neu.secret
    body, signature = signiert(alt.secret, RECHNUNG)
    assert schicke(Client(), alt.token, "on_submit", body, signature).status_code == 404
    body, signature = signiert(neu.secret, RECHNUNG)
    assert schicke(Client(), neu.token, "on_submit", body, signature).status_code == 200


def test_heikles_nur_frisch_angemeldet_und_nur_admins(chefin, frappe, verbindung):
    client = angemeldet(chefin)
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    for path, method in (("/api/automationen/frappe/settings", "put"), ("/api/automationen/frappe/sync", "post"),
                         ("/api/automationen/frappe/secret", "post")):
        response = getattr(client, method)(path, data={"triggers": []}, content_type="application/json")
        assert response.status_code == 403 and response.json().get("code") == "reauth_required", path
    gast = get_user_model().objects.create_user("gast", password=PASSWORD)
    assert angemeldet(gast).get("/api/automationen/frappe/settings").status_code in (403, 404)
    # Token und Geheimnis gibt die Seite nie heraus.
    text = angemeldet(chefin).get("/api/automationen/frappe/settings").content.decode()
    settings = FrappeAutomationSettings.load()
    assert settings.token not in text and settings.secret not in text


# --- Aktionen ----------------------------------------------------------------------------


def test_werkzeuge_sind_aktionen_fuer_regeln(chefin, frappe, verbindung):
    names = {tool["name"] for tool in regeln(angemeldet(chefin))["tools"]}
    assert {"frappe_insert", "frappe_set_value", "frappe_submit", "frappe_comment"} <= names
    result = MCP_TOOLS["frappe_insert"].handler(chefin, {"doctype": "Customer", "values": {"customer_name": "Muster"}})
    assert result["name"] == "Customer-1" and result["url"].startswith("https://frappe.firma.test/app/customer/")
    MCP_TOOLS["frappe_comment"].handler(chefin, {"doctype": "Customer", "name": "Customer-1", "text": "Hallo"})
    assert frappe.docs["Comment"][0]["reference_name"] == "Customer-1"


@pytest.mark.parametrize("doctype", ["Server Script", "server script", "  System  Console ", "User", "DocType",
                                     "Custom DocPerm", "Webhook", "../method/frappe.client.get_list", "Customer/../User",
                                     "..", "."])
@pytest.mark.parametrize("tool", ["frappe_insert", "frappe_set_value", "frappe_submit", "frappe_comment"])
def test_heikle_doctypes_und_pfade_werden_abgelehnt(chefin, frappe, verbindung, tool, doctype):
    """Gesperrte DocTypes und Pfade im DocType - abgelehnt, bevor etwas nach Frappe geht (MCP wie Regel)."""
    from core.backend.registry import McpToolError

    arguments = {"doctype": doctype, "name": "x", "field": "script", "value": "1", "text": "Hallo",
                 "values": {"script": "1"}}
    with pytest.raises(McpToolError):
        MCP_TOOLS[tool].handler(chefin, arguments)
    assert frappe.requests == []


def test_gesperrte_doctypes_fehlen_in_der_auswahl(chefin, frappe, verbindung):
    from . import actions

    assert actions.blocked("Server Script") and actions.blocked("data import") and not actions.blocked("Customer")
    options = angemeldet(chefin).get("/api/automationen/frappe/meta/doctypes").json()["options"]
    assert options and not any(actions.blocked(o["value"]) for o in options)


# --- Vorlagen ----------------------------------------------------------------------------


def test_vorlage_organisation_wird_kunde_wird_regel(chefin, frappe, verbindung, django_capture_on_commit_callbacks):
    client = angemeldet(chefin)
    catalog = client.get("/api/automationen").json()["catalog"]
    assert {"crm.organisation_wird_kunde", "frappe.rechnung_gebucht", "frappe.helpdesk_ticket"} <= \
        {entry["id"] for entry in catalog if entry["provider"] == "frappe"}
    response = client.post("/api/automationen/installed", content_type="application/json",
                           data={"provider": "frappe", "template": "crm.organisation_wird_kunde"})
    assert response.status_code == 200, response.content
    automation = eingespielt(client)
    rule = regel(client, automation["remote_id"])
    assert rule["config"]["tool"] == "frappe_insert" and rule["config"]["arguments"]["values"]["customer_name"] == "{name}"
    info = next(a for a in response.json()["automations"] if a["provider"] == "frappe")
    assert info["local"] is True and info["webhook"] is None

    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.status_changed", dict(KUNDE))
    regeln_ausfuehren()
    [kunde] = frappe.docs["Customer"]
    assert kunde["customer_name"] == "Muster GmbH" and "O-7" in kunde["customer_details"]
    assert client.get(f"/api/automationen/installed/{automation['id']}/runs").json()["runs"][0]["status"] == "success"

    # Ausschalten und entfernen gehen auf die Regel.
    client.put(f"/api/automationen/installed/{automation['id']}", content_type="application/json", data={"active": False})
    assert rule_enabled(rule["id"]) is False
    client.delete(f"/api/automationen/installed/{automation['id']}")
    assert rule_enabled(rule["id"]) is None


def test_vorlage_rechnung_gebucht_legt_ausloeser_an_und_mailt(chefin, frappe, verbindung,
                                                              django_capture_on_commit_callbacks):
    client = angemeldet(chefin)
    response = client.post("/api/automationen/installed", content_type="application/json",
                           data={"provider": "frappe", "template": "frappe.rechnung_gebucht"})
    assert response.status_code == 200, response.content
    assert "WebSuite: Sales Invoice on_submit" in frappe.webhooks
    rule = regel(client, eingespielt(client)["remote_id"])
    assert rule["event"] == "frappe.sales_invoice.on_submit" and rule["config"]["to"] == "chefin@firma.test"

    settings = FrappeAutomationSettings.load()
    body, signature = signiert(settings.secret, {**RECHNUNG, "currency": "EUR", "due_date": "2026-11-10"})
    with django_capture_on_commit_callbacks(execute=True):
        assert schicke(Client(), settings.token, "on_submit", body, signature).status_code == 200
    regeln_ausfuehren()
    [message] = mail.outbox
    assert message.to == ["chefin@firma.test"] and "ACC-SINV-2026-00001" in message.subject
    assert "Muster GmbH: 1190.0 EUR" in message.body


# --- Was in Frappe selbst laeuft -------------------------------------------------------------


def test_liste_und_schalten_der_automationen_in_frappe(chefin, frappe, verbindung):
    client = angemeldet(chefin)
    group = next(g for g in client.get("/api/automationen/external").json()["providers"] if g["provider"] == "frappe")
    assert not group["error"]
    by_id = {item["id"]: item for item in group["items"]}
    note = by_id["Notification|Rechnung faellig"]
    assert note["enabled"] and note["switchable"] and note["app"] == "erpnext"
    assert note["kind"] == "automationen.frappe.kind.notification"
    assert note["url"] == "https://frappe.firma.test/app/notification/Rechnung%20faellig"
    assert not by_id["Workflow|Freigabe"]["switchable"]

    response = client.put("/api/automationen/external/frappe/Notification|Rechnung faellig",
                          content_type="application/json", data={"enabled": False})
    assert response.status_code == 200 and frappe.notifications["Rechnung faellig"]["enabled"] == 0
    assert client.put("/api/automationen/external/frappe/Workflow|Freigabe", content_type="application/json",
                      data={"enabled": False}).status_code == 502


# --- Aus heisst aus ------------------------------------------------------------------------------


def test_aus_heisst_aus(chefin, frappe, verbindung, settings, django_capture_on_commit_callbacks):
    stand = ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"))
    client = angemeldet(chefin)
    client.post("/api/automationen/installed", content_type="application/json",
                data={"provider": "frappe", "template": "crm.organisation_wird_kunde"})
    rule_id = eingespielt(client)["remote_id"]
    frappe.requests.clear()

    write_state(settings.DATA_DIR, ModuleState(("automationen",), frozenset({"automationen.frappe"})))

    # Router weg - auch der oeffentliche Webhook.
    assert client.get("/api/automationen/frappe/settings").status_code == 404
    body, signature = signiert(stand.secret, RECHNUNG)
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        assert schicke(Client(), stand.token, "on_submit", body, signature).status_code == 404
    assert not callbacks
    # Kein Programm, keine Vorlagen, nichts aus Frappe in der Liste.
    overview = client.get("/api/automationen").json()
    assert "frappe" not in {p["name"] for p in overview["providers"]}
    assert not [entry for entry in overview["catalog"] if entry["provider"] == "frappe"]
    assert "frappe" not in {g["provider"] for g in client.get("/api/automationen/external").json()["providers"]}
    # Keine Aktionen fuer Regeln - und eine vorhandene Regel ruft Frappe nicht mehr.
    tools = {t["name"] for t in regeln(client)["tools"]}
    assert not tools & {"frappe_insert", "frappe_set_value", "frappe_submit", "frappe_comment"}
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("crm.organization.status_changed", dict(KUNDE))
    regeln_ausfuehren()
    [run] = rule_runs(rule_id)
    assert run["status"] == "error"
    assert not frappe.requests


# --- Stand drueben und Felder fuer Formulare --------------------------------------------


def test_stand_zeigt_was_drueben_wirklich_steht(chefin, frappe, verbindung):
    ausloeser(chefin, frappe, ("Sales Invoice", "on_submit"), ("HD Ticket", "after_insert"))
    client = angemeldet(chefin)
    stand = client.get("/api/automationen/frappe/status").json()
    assert stand == {"ok": True, "error": "",
                     "webhooks": {"Sales Invoice|on_submit": True, "HD Ticket|after_insert": True}}

    # Drueben ausgeschaltet und einer geloescht - die Seite sagt es, statt dem eigenen Stand zu glauben.
    frappe.webhooks["WebSuite: Sales Invoice on_submit"]["enabled"] = 0
    del frappe.webhooks["WebSuite: HD Ticket after_insert"]
    assert client.get("/api/automationen/frappe/status").json()["webhooks"] == {"Sales Invoice|on_submit": False}
    # Fremde Webhooks (anderes Token) zaehlen nicht mit.
    frappe.webhooks["Fremd"] = {"name": "Fremd", "webhook_doctype": "Customer", "webhook_docevent": "on_update",
                                "request_url": "https://anders.example/hook", "enabled": 1}
    assert "Customer|on_update" not in client.get("/api/automationen/frappe/status").json()["webhooks"]


def test_stand_ohne_frappe_ist_ein_fehler_statt_einer_liste(chefin, frappe, verbindung):
    verbindung.secret = "falsch"
    verbindung.save()
    stand = angemeldet(chefin).get("/api/automationen/frappe/status").json()
    assert stand["ok"] is False and stand["error"] and stand["webhooks"] == {}


def test_felder_eines_doctype_nur_einfache(chefin, frappe, verbindung):
    client = angemeldet(chefin)
    options = client.get("/api/automationen/frappe/meta/fields", {"doctype": "Sales Invoice"}).json()["options"]
    # Tabellen (Positionen) taugen nicht fuer Webhooks und Formulare.
    assert [o["value"] for o in options] == ["customer_name", "grand_total", "currency", "due_date"]
    assert options[1] == {"value": "grand_total", "label": "Summe", "detail": "Currency", "required": False}
    kunde = client.get("/api/automationen/frappe/meta/fields", {"doctype": " Customer "}).json()["options"]
    assert kunde == [{"value": "customer_name", "label": "Name", "detail": "Data", "required": True}]
    # Ohne DocType fragt die Seite Frappe gar nicht erst.
    before = len(frappe.requests)
    assert client.get("/api/automationen/frappe/meta/fields", {"doctype": "  "}).json() == {"options": []}
    assert len(frappe.requests) == before
    # Einen unbekannten DocType meldet Frappe - die Seite sagt es lesbar weiter.
    response = client.get("/api/automationen/frappe/meta/fields", {"doctype": "Gibt Es Nicht"})
    assert response.status_code == 502 and "Gibt Es Nicht" in response.json()["detail"]


def test_stand_und_felder_nur_fuer_admins(chefin, frappe, verbindung):
    gast = angemeldet(get_user_model().objects.create_user("gast", password=PASSWORD))
    for path in ("/api/automationen/frappe/status", "/api/automationen/frappe/meta/fields?doctype=Customer"):
        assert gast.get(path).status_code == 403, path
    assert frappe.requests == []
    assert Client().get("/api/automationen/frappe/status").status_code == 401
