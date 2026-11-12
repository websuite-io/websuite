"""
WebSuite als Produkt - was die Tests des Core frueher am echten Produkt prueften (Stufe 5 in
docs/roadmap/v1-3-2/core-und-websuite.md). Der Core prueft sich ohne Module selbst; hier steht, was
nur mit `products/websuite` und seinen Modulen gilt. Zieht mit WebSuite ins eigene Repository.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import EventRecord
from core.backend.platform.portal import create_portal_user
from core.backend.registry.activation import load_product, resolve_product

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


@pytest.fixture
def angemeldet(client, db):
    create_portal_user(username="kunde", email="k@example.org", password=PASSWORD, module="kundenportal", subject="org-1")
    response = client.post("/api/auth/login", data=json.dumps({"username": "kunde", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return client


def test_das_echte_produkt_laesst_sich_laden():
    produkt = load_product("websuite")
    # Das CRM haengt von `scripts` ab und kommt deshalb danach, die Tickets nach dem CRM; die
    # Buchhaltung (`erpnext`) nach Frappe, auf dem sie laeuft.
    assert [m.name for m in produkt.modules] == ["dashboard", "desktop", "scripts", "crm", "tickets", "projekte", "leistungen", "frappe", "erpnext", "webseiten", "kampagnen", "kundenportal", "libreworkspace", "store", "doku", "automationen", "kpi", "zugaenge", "ki", "demo", "mail", "learn"]
    assert produkt.apps == [
        "core.extensions.api_keys.backend",
        "core.extensions.mcp.backend",
        "core.extensions.oidc.backend",
        "core.extensions.onboarding.backend",
        "core.extensions.updates.backend",
        "core.extensions.webhooks.backend",
        "modules.dashboard.backend", "modules.desktop.backend", "modules.scripts.backend", "modules.crm.backend",
        "modules.tickets.backend", "modules.projekte.backend", "modules.leistungen.backend", "modules.frappe.backend", "modules.erpnext.backend", "modules.webseiten.backend", "modules.kampagnen.backend", "modules.kundenportal.backend",
        "modules.libreworkspace.backend", "modules.store.backend", "modules.doku.backend",
        "modules.automationen.backend", "modules.kpi.backend", "modules.zugaenge.backend", "modules.ki.backend", "modules.demo.backend", "modules.mail.backend", "modules.learn.backend",
        # Erweiterungen mit Backend kommen nach den Modulen.
        "modules.dashboard.extensions.calendar.backend",
        "modules.dashboard.extensions.nextcloud.backend",
        "modules.dashboard.extensions.system.backend",
        "modules.dashboard.extensions.web.backend",
        "modules.dashboard.extensions.zahlen.backend",
        "modules.dashboard.extensions.zitat.backend",
        "modules.desktop.extensions.support.backend",
        "modules.scripts.extensions.coach.backend",
        "modules.crm.extensions.anrufe.backend",
        "modules.crm.extensions.frappe_crm.backend",
        "modules.crm.extensions.gespraeche.backend",
        "modules.crm.extensions.ki.backend",
        "modules.crm.extensions.mail.backend",
        "modules.crm.extensions.nextcloud.backend",
        "modules.crm.extensions.nocodb.backend",
        "modules.tickets.extensions.helpdesk.backend",
        "modules.tickets.extensions.ki.backend",
        "modules.tickets.extensions.mail.backend",
        "modules.tickets.extensions.nextcloud_deck.backend",
        "modules.tickets.extensions.nocodb.backend",
        "modules.tickets.extensions.zufriedenheit.backend",
        "modules.projekte.extensions.bausteine.backend",
        "modules.projekte.extensions.deck.backend",
        "modules.projekte.extensions.leistungen.backend",
        "modules.projekte.extensions.nocodb.backend",
        "modules.projekte.extensions.tickets.backend",
        "modules.leistungen.extensions.nocodb.backend",
        "modules.kampagnen.extensions.umami.backend",
        "modules.kundenportal.extensions.bausteine.backend",
        "modules.kundenportal.extensions.dokumente.backend",
        "modules.kundenportal.extensions.ki.backend",
        "modules.kundenportal.extensions.leistungen.backend",
        "modules.kundenportal.extensions.projekte.backend",
        "modules.kundenportal.extensions.rechnungen.backend",
        "modules.libreworkspace.extensions.cockpit.backend",
        "modules.libreworkspace.extensions.protokoll.backend",
        "modules.libreworkspace.extensions.uptimekuma.backend",
        "modules.libreworkspace.extensions.wazuh.backend",
        "modules.automationen.extensions.activepieces.backend",
        "modules.automationen.extensions.frappe.backend",
        "modules.automationen.extensions.n8n.backend",
        "modules.kpi.extensions.insights.backend",
        "modules.zugaenge.extensions.vaultwarden.backend",
        "modules.ki.extensions.libreworkspace.backend",
        "modules.ki.extensions.n8n.backend",
    ]
    assert [e.id for e in produkt.extensions] == ["core.api_keys", "core.mcp", "core.oidc", "core.onboarding", "core.updates", "core.webhooks", "dashboard.beispiele", "dashboard.calendar", "dashboard.links", "dashboard.nextcloud", "dashboard.system", "dashboard.web", "dashboard.zahlen", "dashboard.zitat", "desktop.support", "scripts.coach", "scripts.video", "scripts.whisper", "scripts.word", "crm.anrufe", "crm.frappe_crm", "crm.gespraeche", "crm.handy", "crm.ki", "crm.mail", "crm.nextcloud", "crm.nocodb", "tickets.helpdesk", "tickets.ki", "tickets.mail", "tickets.nextcloud_deck",
                                                  "tickets.nocodb", "tickets.zufriedenheit", "projekte.bausteine", "projekte.deck", "projekte.gantt", "projekte.leistungen", "projekte.nocodb", "projekte.tickets",
                                                  "leistungen.nocodb", "kampagnen.umami", "kundenportal.bausteine", "kundenportal.dokumente", "kundenportal.ki", "kundenportal.leistungen", "kundenportal.projekte", "kundenportal.rechnungen", "libreworkspace.cockpit", "libreworkspace.protokoll", "libreworkspace.uptimekuma", "libreworkspace.wazuh", "automationen.activepieces", "automationen.frappe",
                                                  "automationen.n8n", "kpi.insights",
                                                  "zugaenge.vaultwarden", "ki.libreworkspace", "ki.n8n"]
    assert produkt.required == frozenset({"dashboard", "desktop", "store"})
    arten = {m.name: m.kind for m in produkt.modules}
    assert arten["dashboard"] == arten["desktop"] == "system"


def test_websuite_setzt_libre_workspace(settings):
    """Die Vorgaben von WebSuite - wie bisher fest im Core, jetzt aus dem Produkt."""
    assert settings.PRODUCT.oidc["name"] == "Libre Workspace"
    if "MODULSTACK_OIDC_SCOPES" not in __import__("os").environ:
        assert settings.MODULSTACK_OIDC["SCOPES"] == "openid profile email groups admin"


def test_frueherer_name_und_eigene_version():
    """Server mit dem alten Namen (`modulstack_app`) laufen weiter; WebSuite zaehlt selbst."""
    assert resolve_product("modulstack_app") == "websuite"
    produkt = load_product("websuite")
    assert produkt.version == "0.8.1" and produkt.homepage == "https://websuite.io"


def test_katalog_des_crm(client, db, django_capture_on_commit_callbacks):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    with django_capture_on_commit_callbacks(execute=True):
        client.post("/api/db/crm_organizations", data=json.dumps({"name": "Acme"}), content_type="application/json")
    data = client.get("/api/modules/crm/data").json()
    events = {e["name"]: e for e in data["events"]}
    created = events["crm.organization.created"]
    assert created["count"] == 1 and created["last_at"] and "status" in created["fields"]
    # Bis CRM 1.0 kommt „Lead angelegt“ als Alias mit.
    assert events["crm.lead.created"]["count"] == 1 and "organization_id" in events["crm.lead.created"]["fields"]
    tables = {t["name"] for t in data["tables"]}
    assert tables >= {"crm_organizations", "crm_contacts", "crm_activities"} and "crm_leads" not in tables
    assert "/api/crm" in data["apis"]

    erweiterung = client.get("/api/modules/crm.anrufe/data").json()
    assert [t["name"] for t in erweiterung["tables"]] == ["crm_call_types"]
    assert erweiterung["apis"] == ["/api/crm/anrufe"]

    kern = client.get("/api/modules/core/data").json()
    assert {"core.schedule.failed", "core.schedule.recovered"} <= {e["name"] for e in kern["events"]}


def test_ein_echtes_modul_sammelt_mit(client, db, django_capture_on_commit_callbacks):
    """Das CRM meldet „Organisation angelegt“ - sie steht im Speicher, mit dem Konto, das sie anlegte (seit CRM 0.9
    ohne Leads; „Lead angelegt“ kommt bis CRM 1.0 als Alias mit)."""
    import json

    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    with django_capture_on_commit_callbacks(execute=True):
        org = client.post("/api/db/crm_organizations", data=json.dumps({"name": "Acme"}),
                          content_type="application/json").json()[0]
    created = EventRecord.objects.get(kind="crm.organization.created")
    assert created.source == "crm" and created.subject_type == "crm.organization" and created.actor.username == "anna"
    assert created.subject_id == org["id"]
    alias = EventRecord.objects.get(kind="crm.lead.created")
    assert alias.actor.username == "anna" and alias.properties.get("organization_id") == org["id"]


def test_pflichtmodul_laesst_sich_nicht_deinstallieren(admin, settings):
    from dataclasses import replace

    settings.PRODUCT = replace(settings.PRODUCT, required=frozenset({"dashboard"}))
    antwort = admin.post("/api/modules/dashboard/uninstall", {"drop_tables": False}, content_type="application/json")
    assert antwort.status_code == 409 and "fest zu diesem Produkt" in antwort.json()["detail"]
    liste = {m["name"]: m for m in admin.get("/api/modules").json()["modules"]}
    assert liste["dashboard"]["removable"] is False


def test_portal_konto_bekommt_nur_sein_portal_als_eingeschaltet(angemeldet):
    """
    `/api/modules` bleibt zu; `/api/modules/enabled` nennt nur das Portal und seine Erweiterungen - dazu
    Erweiterungen anderer Module, die zum Portal gehoeren (`serves_portal`, Core 1.3.8: `tickets.zufriedenheit`).
    """
    from core.backend.platform.portal import serves_portal

    assert angemeldet.get("/api/modules").status_code == 403
    antwort = angemeldet.get("/api/modules/enabled")
    assert antwort.status_code == 200, antwort.content
    ids = antwort.json()["enabled"]
    assert "kundenportal" in ids and all(serves_portal(i, "kundenportal") for i in ids)
    assert "tickets" not in ids and "crm" not in ids


def test_rechtliches_von_websuite(admin):
    """`legal` in product.json: Zusatzbedingungen, Marke, Partnerschaften aus `licenses/`."""
    assert "7(e)" in admin.get("/api/license/text/terms").content.decode()
    assert "Markenrichtlinie" in admin.get("/api/license/text/trademarks").content.decode()
    assert "Partnerschaften" in admin.get("/api/license/text/commercial").content.decode()


def test_n8n_und_activepieces_brauchen_webhooks_und_schluessel():
    produkt = load_product("websuite")
    for ext in ("automationen.n8n", "automationen.activepieces"):
        assert {"core.webhooks", "core.api_keys"} <= set(produkt.extension(ext).depends_on), ext
