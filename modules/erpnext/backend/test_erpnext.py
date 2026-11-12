"""ERPNext 0.1: Verbindung, Kunden zuordnen und anlegen, Rechnungen holen, PDF - gegen ein nachgebautes ERPNext.

Die Formen der Antworten stammen aus einem echten ERPNext 16 (`frappe/erpnext:v16`, 19.10.2026).
Seit 26.10.2026 ueber die Verbindung `frappe` und den Client des Moduls Frappe; alte Verbindungen der
Art `erpnext` werden umgestellt (Migration 0002) oder - falls doch eine auftaucht - weiter gelesen.
"""

import json

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS, SCHEDULES

from modules.frappe.public import NotConfigured, required_apps

from . import sync
from .models import CustomerLink, ErpSettings, Invoice
from .sync import test_connection as pruefe_verbindung

Organization = apps.get_model("crm", "Organization")
PASSWORD = "geheim123"


class FakeErp:
    def __init__(self):
        self.customers = [{"name": "Acme GmbH", "customer_name": "Acme GmbH"}]
        self.invoices = [
            {"name": "ACC-SINV-2026-00001", "customer": "Acme GmbH", "posting_date": "2026-10-19",
             "due_date": "2026-11-02", "grand_total": 360.0, "outstanding_amount": 360.0, "currency": "EUR",
             "status": "Unpaid", "docstatus": 1, "company": "Probe GmbH"},
        ]
        self.companies = [{"name": "Probe GmbH", "abbr": "PG", "default_currency": "EUR",
                           "chart_of_accounts": "SKR04 mit Kontonummern"}]
        self.created_companies = []

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != "token key:secret":
            return httpx.Response(401, json={"exc_type": "AuthenticationError"})
        path = request.url.path
        if path == "/api/method/frappe.auth.get_logged_user":
            return httpx.Response(200, json={"message": "Administrator"})
        if path == "/api/resource/Company" and request.method == "GET":
            return httpx.Response(200, json={"data": self.companies})
        if path == "/api/resource/Company" and request.method == "POST":
            body = json.loads(request.content)
            self.created_companies.append(body)
            entry = {"name": body["company_name"], "abbr": body["abbr"], "default_currency": body["default_currency"],
                     "chart_of_accounts": body["chart_of_accounts"]}
            self.companies.append(entry)
            return httpx.Response(200, json={"data": entry})
        if path == "/api/resource/Customer" and request.method == "GET":
            return httpx.Response(200, json={"data": self.customers})
        if path == "/api/resource/Customer" and request.method == "POST":
            body = json.loads(request.content)
            entry = {"name": body["customer_name"], "customer_name": body["customer_name"]}
            self.customers.append(entry)
            return httpx.Response(200, json={"data": entry})
        if path == "/api/resource/Sales Invoice":
            rows = self.invoices
            for field, _, values in json.loads(request.url.params["filters"]):
                rows = [i for i in rows if i[field] in values]
            return httpx.Response(200, json={"data": rows})
        if path == "/api/method/frappe.utils.print_format.download_pdf":
            return httpx.Response(200, content=b"%PDF-1.4 probe", headers={"content-type": "application/pdf"})
        return httpx.Response(404, json={})


@pytest.fixture
def erp(monkeypatch, db):
    fake = FakeErp()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    connection = Connection.objects.create(kind="frappe", label="ERP", url="https://erp.example",
                                           secret="secret", options={"api_key": "key"})
    ErpSettings.objects.create(pk=1, connection_id=str(connection.id))
    return fake


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    client.login(username="chefin", password=PASSWORD)
    return client


def test_angemeldet():
    # Keine eigene Art mehr: die Buchhaltung meldet `frappe` mit an (fuer „wird genutzt von“) und braucht ERPNext.
    assert "erpnext" not in CONNECTION_KINDS and "erpnext" in CONNECTION_KINDS["frappe"].modules
    assert "erpnext.sync" in SCHEDULES
    assert required_apps(enabled_only=False)["erpnext"] == ("erpnext",)


def test_pruefung_der_verbindung(erp):
    ok = pruefe_verbindung(Connection.objects.get(kind="frappe"))
    assert ok == {"ok": True, "detail": "angemeldet als Administrator · 1 Firmen", "extra": {"companies": ["Probe GmbH"]}}
    falsch = Connection(kind="frappe", url="https://erp.example", secret="nein", options={"api_key": "key"})
    assert pruefe_verbindung(falsch)["ok"] is False


def test_alte_verbindung_der_art_erpnext_wird_weiter_gelesen(admin, erp):
    """Taucht doch eine Verbindung der alten Art auf (etwa aus einer Sicherung), arbeitet die Buchhaltung mit ihr."""
    Connection.objects.filter(kind="frappe").update(kind="erpnext")
    assert sync.configured()
    assert [c["name"] for c in sync.customers(sync.client())] == ["Acme GmbH"]
    assert admin.get("/api/erpnext/settings").json()["configured"] is True


def test_ohne_eigene_wahl_gilt_die_verbindung_des_moduls_frappe(admin, erp):
    # Das Modul Frappe nimmt die einzige Verbindung `frappe`, solange dort keine gewaehlt ist.
    instanz = Connection.objects.get(kind="frappe")
    ErpSettings.objects.filter(pk=1).update(connection_id="")
    assert sync.configured() and sync.client().base == "https://erp.example"
    # Ohne jede Verbindung: nicht eingerichtet, der Abgleich laeuft nicht.
    instanz.delete()
    assert not sync.configured()
    with pytest.raises(NotConfigured):
        sync.client()
    assert sync.run() == "Nicht eingerichtet."
    assert SCHEDULES["erpnext.sync"].every() == 0


def test_eine_fremde_verbindung_laesst_sich_nicht_waehlen(admin, erp):
    andere = Connection.objects.create(kind="nocodb", label="N", url="https://n.example")
    antwort = admin.put("/api/erpnext/settings", data=json.dumps({"connection_id": str(andere.id)}),
                        content_type="application/json")
    assert antwort.status_code == 400


def test_migration_stellt_alte_verbindungen_um(erp):
    """Migration 0002: aus `erpnext` wird `frappe` - dieselbe Zeile, dieselbe Kennung, nichts geht verloren."""
    import importlib

    from django.apps import apps as live

    umzug = importlib.import_module("modules.erpnext.backend.migrations.0002_connection_frappe")
    alt = Connection.objects.get(kind="frappe")
    alt.kind = "erpnext"
    alt.save()
    umzug.forwards(live, None)
    alt.refresh_from_db()
    assert (alt.kind, alt.url, alt.secret, alt.options["api_key"]) == ("frappe", "https://erp.example", "secret", "key")
    assert ErpSettings.load().connection_id == str(alt.id)
    umzug.backwards(live, None)
    alt.refresh_from_db()
    assert alt.kind == "erpnext"


def test_zuordnen_mit_vorschlag_und_rechnungen(admin, erp):
    acme = Organization.objects.create(name="ACME GmbH", user=get_user_model().objects.get(username="chefin"))
    vorschlag = admin.get("/api/erpnext/customers?organization_name=acme gmbh").json()
    assert vorschlag["suggested"] == "Acme GmbH"
    antwort = admin.put(f"/api/erpnext/organizations/{acme.id}/customer", data=json.dumps({"customer": "Acme GmbH"}),
                        content_type="application/json").json()
    assert antwort["customer"]["name"] == "Acme GmbH"
    assert antwort["invoices"][0] | {} == {**antwort["invoices"][0], "name": "ACC-SINV-2026-00001",
                                           "outstanding_amount": "360.00", "status": "Unpaid"}
    offen = admin.get("/api/erpnext/open").json()["invoices"]
    assert offen[0]["organization_name"] == "ACME GmbH"

    pdf = admin.get("/api/erpnext/invoices/ACC-SINV-2026-00001/pdf")
    assert pdf.status_code == 200 and pdf["Content-Type"] == "application/pdf" and pdf.content.startswith(b"%PDF")
    assert admin.get("/api/erpnext/invoices/FREMD/pdf").status_code == 404

    # Eine Rechnung, die es in ERPNext nicht mehr gibt, verschwindet beim naechsten Lauf.
    erp.invoices.clear()
    assert "0 Rechnungen" in sync.run()
    assert Invoice.objects.count() == 0


def test_kunde_in_erpnext_anlegen(admin, erp):
    neu = Organization.objects.create(name="Neu AG", user=get_user_model().objects.get(username="chefin"))
    antwort = admin.put(f"/api/erpnext/organizations/{neu.id}/customer", data=json.dumps({"create": True}),
                        content_type="application/json").json()
    assert antwort["customer"] == {"name": "Neu AG", "title": "Neu AG"}
    assert any(c["name"] == "Neu AG" for c in erp.customers)
    # Loesen
    admin.put(f"/api/erpnext/organizations/{neu.id}/customer", data=json.dumps({"customer": None}),
              content_type="application/json")
    assert not CustomerLink.objects.filter(organization=neu).exists()


def test_einstellungen_nur_fuer_admins(client, erp):
    get_user_model().objects.create_user("anna", password=PASSWORD)
    client.login(username="anna", password=PASSWORD)
    assert client.get("/api/erpnext/settings").status_code == 403
    org = Organization.objects.create(name="X", user=get_user_model().objects.get(username="anna"))
    assert client.put(f"/api/erpnext/organizations/{org.id}/customer", data=json.dumps({"create": True}),
                      content_type="application/json").status_code == 403
    # Rechnungen sieht ein normales Konto nur mit dem Recht „Rechnungen sehen“ (Einstellungen → Gruppen).
    assert client.get(f"/api/erpnext/organizations/{org.id}").status_code == 403
    assert client.get("/api/erpnext/open").status_code == 403
    from django.conf import settings
    from django.contrib.auth.models import Group

    from core.backend.registry.rights import rights_path, write_rights

    get_user_model().objects.get(username="anna").groups.add(Group.objects.create(name="buchhaltung"))
    write_rights(settings.DATA_DIR, {"groups": {"buchhaltung": ["erpnext.invoices"]}})
    try:
        assert client.get(f"/api/erpnext/organizations/{org.id}").json()["customer"] is None
        assert client.get("/api/erpnext/open").status_code == 200
    finally:
        rights_path(settings.DATA_DIR).unlink(missing_ok=True)


# --- Stufe 5: Company je Unternehmen (Buchhaltung 0.1.1, Core 1.3.5) -------------------------------


def frisch(client, alt=False):
    """Frisch angemeldet (wie nach `/api/auth/reauth`) - oder mit `alt` eine alte Sitzung."""
    import time

    from core.backend.accounts.reauth import SESSION_KEY

    session = client.session
    session[SESSION_KEY] = 0 if alt else time.time()
    session.save()


def put(client, path, body, **extra):
    return client.put(path, data=json.dumps(body), content_type="application/json", **extra)


@pytest.fixture
def zwei(admin, erp):
    """Zwei Unternehmen, je eine Company; derselbe Kunde „Acme GmbH“ kauft bei beiden."""
    from core.backend.database.companies import first_company
    from core.backend.platform.models import Company

    a = first_company()
    b = Company.objects.create(name="OpenMoto", short="OM", position=1, groups=["*"])
    erp.companies.append({"name": "OpenMoto GmbH", "abbr": "OMG", "default_currency": "EUR", "chart_of_accounts": ""})
    erp.invoices.append({"name": "OM-SINV-1", "customer": "Acme GmbH", "posting_date": "2026-10-20",
                         "due_date": "2026-11-03", "grand_total": 99.0, "outstanding_amount": 99.0, "currency": "EUR",
                         "status": "Unpaid", "docstatus": 1, "company": "OpenMoto GmbH"})
    # Eine Company ohne Unternehmen - ihre Rechnungen holt der Abgleich nicht.
    erp.invoices.append({"name": "FREMD-1", "customer": "Acme GmbH", "posting_date": "2026-10-21", "grand_total": 1.0,
                         "outstanding_amount": 1.0, "currency": "EUR", "status": "Unpaid", "docstatus": 1,
                         "company": "Niemand GmbH"})
    acme = Organization.objects.create(name="Acme GmbH", user=get_user_model().objects.get(username="chefin"), company=a)
    CustomerLink.objects.create(organization=acme, customer="Acme GmbH")
    frisch(admin)
    assert put(admin, f"/api/erpnext/companies/{a.pk}", {"erp_company": "Probe GmbH"}).status_code == 200
    antwort = put(admin, f"/api/erpnext/companies/{b.pk}", {"erp_company": "OpenMoto GmbH"})
    assert antwort.status_code == 200, antwort.content
    return {"a": a, "b": b, "acme": acme}


def test_ohne_zuordnung_gehoert_die_einzige_company_dem_ersten_unternehmen(admin, erp):
    """Migration zu Stufe 5: hat ERPNext genau eine Company, bekommt sie das erste Unternehmen - sonst aendert sich nichts."""
    from core.backend.database.companies import first_company
    from .models import ErpCompany

    acme = Organization.objects.create(name="Acme GmbH", user=get_user_model().objects.get(username="chefin"))
    CustomerLink.objects.create(organization=acme, customer="Acme GmbH")
    assert "1 Rechnungen" in sync.run()
    assert list(ErpCompany.objects.values_list("company_id", "erp_company")) == [(first_company().pk, "Probe GmbH")]
    rechnung = Invoice.objects.get()
    assert (rechnung.company_id, rechnung.erp_company) == (first_company().pk, "Probe GmbH")
    liste = admin.get("/api/erpnext/companies").json()
    assert liste["fallback"] is False and liste["companies"][0]["erp_company"] == "Probe GmbH"


def test_ohne_zuordnung_und_mit_mehreren_companies_alles_beim_ersten(admin, erp):
    """Mehrere Companies, nichts zugeordnet: wie vor Stufe 5 - alles gehoert dem ersten Unternehmen."""
    from core.backend.database.companies import first_company
    from .models import ErpCompany

    erp.companies.append({"name": "Zweite GmbH", "abbr": "ZG", "default_currency": "EUR", "chart_of_accounts": ""})
    acme = Organization.objects.create(name="Acme GmbH", user=get_user_model().objects.get(username="chefin"))
    CustomerLink.objects.create(organization=acme, customer="Acme GmbH")
    sync.run()
    assert not ErpCompany.objects.exists()
    assert Invoice.objects.get().company_id == first_company().pk
    assert admin.get("/api/erpnext/companies").json()["fallback"] is True


def test_rechnungen_je_unternehmen(admin, zwei):
    acme = zwei["acme"]
    sync.run()
    assert set(Invoice.objects.values_list("name", "company_id")) == {
        ("ACC-SINV-2026-00001", zwei["a"].pk), ("OM-SINV-1", zwei["b"].pk)}
    nur_a = {"HTTP_X_COMPANY": str(zwei["a"].pk)}
    nur_b = {"HTTP_X_COMPANY": str(zwei["b"].pk)}

    def namen(antwort):
        assert antwort.status_code == 200, antwort.content
        return sorted(i["name"] for i in antwort.json()["invoices"])

    assert namen(admin.get(f"/api/erpnext/organizations/{acme.id}", **nur_a)) == ["ACC-SINV-2026-00001"]
    assert namen(admin.get(f"/api/erpnext/organizations/{acme.id}", **nur_b)) == ["OM-SINV-1"]
    # Unter „Alle“: alle sichtbaren, jede mit ihrem Unternehmen.
    alle = admin.get(f"/api/erpnext/organizations/{acme.id}").json()["invoices"]
    assert {(i["name"], i["company_id"]) for i in alle} == {("ACC-SINV-2026-00001", str(zwei["a"].pk)),
                                                           ("OM-SINV-1", str(zwei["b"].pk))}
    assert namen(admin.get("/api/erpnext/open", **nur_b)) == ["OM-SINV-1"]
    assert admin.get("/api/erpnext/invoices/OM-SINV-1/pdf", **nur_a).status_code == 404
    assert admin.get("/api/erpnext/invoices/OM-SINV-1/pdf", **nur_b).status_code == 200


def test_konto_nur_in_einem_unternehmen_sieht_nur_dessen_rechnungen(client, zwei):
    from django.conf import settings
    from django.contrib.auth.models import Group

    from core.backend.platform.models import Company, CompanyMember
    from core.backend.registry.rights import rights_path, write_rights

    sync.run()
    Company.objects.filter(pk=zwei["b"].pk).update(groups=[])
    Company.objects.filter(pk=zwei["a"].pk).update(groups=[])
    om = get_user_model().objects.create_user("otto", password=PASSWORD)
    om.groups.add(Group.objects.create(name="buchhaltung"))
    CompanyMember.objects.create(company=zwei["b"], user=om)
    write_rights(settings.DATA_DIR, {"groups": {"buchhaltung": ["erpnext.invoices"]}})
    try:
        client.login(username="otto", password=PASSWORD)
        assert [i["name"] for i in client.get("/api/erpnext/open").json()["invoices"]] == ["OM-SINV-1"]
        assert client.get("/api/erpnext/invoices/ACC-SINV-2026-00001/pdf").status_code == 404
        # Ein fremdes Unternehmen per Kopf: 403, wie ueberall.
        assert client.get("/api/erpnext/open", HTTP_X_COMPANY=str(zwei["a"].pk)).status_code == 403
    finally:
        rights_path(settings.DATA_DIR).unlink(missing_ok=True)


def test_company_zuordnen_nur_admin_frisch_und_eindeutig(admin, zwei, client):
    a, b = zwei["a"], zwei["b"]
    # Dieselbe Company fuer zwei Unternehmen: nein.
    assert put(admin, f"/api/erpnext/companies/{b.pk}", {"erp_company": "Probe GmbH"}).status_code == 400
    # Eine, die es in ERPNext nicht gibt: nein.
    assert put(admin, f"/api/erpnext/companies/{b.pk}", {"erp_company": "Erfunden AG"}).status_code == 400
    # Alte Sitzung: erst neu anmelden.
    frisch(admin, alt=True)
    antwort = put(admin, f"/api/erpnext/companies/{b.pk}", {"erp_company": ""})
    assert antwort.status_code == 403 and antwort.json()["code"] == "reauth_required"
    # Kein Admin: 403.
    get_user_model().objects.create_user("anna", password=PASSWORD)
    client.login(username="anna", password=PASSWORD)
    frisch(client)
    assert client.get("/api/erpnext/companies").status_code == 403
    assert put(client, f"/api/erpnext/companies/{a.pk}", {"erp_company": ""}).status_code == 403


def test_company_loesen_leert_den_zwischenspeicher(admin, zwei):
    from .models import ErpCompany

    sync.run()
    assert put(admin, f"/api/erpnext/companies/{zwei['b'].pk}", {"erp_company": ""}).status_code == 200
    assert not ErpCompany.objects.filter(company=zwei["b"]).exists()
    assert not Invoice.objects.filter(company=zwei["b"]).exists()
    # Der naechste Abgleich holt sie nicht mehr: OpenMoto GmbH gehoert keinem Unternehmen.
    sync.run()
    assert list(Invoice.objects.values_list("name", flat=True)) == ["ACC-SINV-2026-00001"]


def test_company_in_erpnext_anlegen(admin, zwei, erp):
    from core.backend.platform.models import Company

    drei = Company.objects.create(name="Werkstatt Nord", short="WN", position=2)
    antwort = put(admin, f"/api/erpnext/companies/{drei.pk}", {"create": {"name": "Werkstatt Nord GmbH", "abbr": "wn"}})
    assert antwort.status_code == 200, antwort.content
    assert erp.created_companies == [{
        "company_name": "Werkstatt Nord GmbH", "abbr": "WN", "default_currency": "EUR", "country": "Germany",
        "create_chart_of_accounts_based_on": "Standard Template", "chart_of_accounts": "SKR04 mit Kontonummern"}]
    zeile = next(c for c in antwort.json()["companies"] if c["id"] == str(drei.pk))
    assert zeile["erp_company"] == "Werkstatt Nord GmbH"
    # Name oder Kuerzel schon vergeben, Kuerzel ungueltig: 400, ohne ERPNext zu fragen.
    vier = Company.objects.create(name="Vier", short="VI", position=3)
    for falsch in ({"name": "Probe GmbH", "abbr": "NEU"}, {"name": "Neu GmbH", "abbr": "PG"},
                   {"name": "Neu GmbH", "abbr": "zu-lang-und-falsch"}, {"name": "<b>x</b>", "abbr": "X"}):
        assert put(admin, f"/api/erpnext/companies/{vier.pk}", {"create": falsch}).status_code == 400, falsch
    assert len(erp.created_companies) == 1


def test_fehler_aus_frappe_ohne_interna(admin, zwei, erp, monkeypatch):
    """Lehnt ERPNext das Anlegen ab, kommt nur die Meldung fuer Menschen an - kein Traceback, kein Pfad."""
    from core.backend.platform.models import Company

    original = erp.handler

    def ablehnen(request):
        if request.url.path == "/api/resource/Company" and request.method == "POST":
            return httpx.Response(417, json={"exception": "frappe.exceptions.ValidationError: /home/frappe/bench",
                                             "_server_messages": json.dumps([json.dumps({"message": "Ungültiger Kontenrahmen"})])})
        return original(request)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(ablehnen))
    drei = Company.objects.create(name="Drei", short="DR", position=2)
    antwort = put(admin, f"/api/erpnext/companies/{drei.pk}", {"create": {}})
    assert antwort.status_code == 502
    assert "Kontenrahmen" in antwort.json()["detail"] and "/home" not in antwort.json()["detail"]


def test_werkzeuge_fuer_ki_und_mcp_lesen_wie_die_app(admin, zwei):
    """`erpnext_invoices`/`erpnext_open_items`: dieselben Grenzen wie die App - Recht, Unternehmen, Organisation."""
    from core.backend.database.companies import selecting
    from core.backend.platform import local_tools
    from core.backend.registry import MCP_TOOLS

    sync.run()
    chefin = get_user_model().objects.get(username="chefin")
    acme = zwei["acme"]
    assert {"erpnext_invoices", "erpnext_open_items"} <= {t.name for t in local_tools.usable(chefin, writes=False)}

    def lauf(name, arguments, user=chefin):
        answer = local_tools.run(user, MCP_TOOLS[name], arguments, via="mcp")
        return answer["isError"], answer.get("structuredContent") or answer["content"][0]["text"]

    fehler, inhalt = lauf("erpnext_invoices", {"organization_id": str(acme.pk)})
    assert not fehler and {i["name"] for i in inhalt["invoices"]} == {"ACC-SINV-2026-00001", "OM-SINV-1"}
    with selecting(str(zwei["b"].pk)):
        fehler, inhalt = lauf("erpnext_open_items", {})
    assert not fehler and [i["name"] for i in inhalt["invoices"]] == ["OM-SINV-1"]
    fehler, inhalt = lauf("erpnext_invoices", {"organization_id": "00000000-0000-0000-0000-000000000000"})
    assert fehler and "gibt es nicht" in inhalt

    # Ohne das Recht „Rechnungen sehen“ nichts.
    ben = get_user_model().objects.create_user("ben")
    fehler, inhalt = lauf("erpnext_open_items", {}, user=ben)
    assert fehler and "Recht" in inhalt
