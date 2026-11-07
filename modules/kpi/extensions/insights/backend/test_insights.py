"""
Frappe Insights (KPI 0.2): Diagramme fuer alle und vom Administrator freigegeben, Daten normalisiert,
CSV nur mit Recht, Gesamtfrist, Warnungen per Webhook als Ereignis - und aus heisst aus. Das Netz ist nachgebaut (`FakeInsights`), in beiden
Fassungen: Insights 3.15 (`run_doc_method`, DocShare) und Insights 4 (`insights.api.view`, `visibility`).
"""

import json
from urllib.parse import parse_qs, unquote

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as outbound
from core.backend.platform.exports import grant_export
from core.backend.platform.models import Connection, EventRecord
from core.backend.registry import EVENTS
from core.backend.registry.state import ModuleState, write_state

from .insights import normalize, to_csv
from .models import InsightsSettings

PASSWORD = "ein-langes-Passwort-17"
BAR_CONFIG = {"x_axis": {"dimension": {"dimension_name": "module", "column_name": "module", "data_type": "String"}},
              "y_axis": {"series": [{"measure": {"measure_name": "count_of_rows", "column_name": "count", "aggregation": "count"}}]}}
NUMBER_CONFIG = {"number_columns": [{"measure_name": "count_of_rows"}], "number_column_options": [{"suffix": " Stk."}],
                 "comparison": True, "date_column": {"dimension_name": "creation"}}
ROWS = [{"module": "Core", "count_of_rows": 105}, {"module": "Desk", "count_of_rows": 67}]
COLUMNS = [{"name": "module", "type": "String"}, {"name": "count_of_rows", "type": "Integer"}]


class FakeInsights:
    """Eine Site mit Insights - zwei Dashboards (eins fuer alle, eins privat), vier Diagramme."""

    def __init__(self, version="3.15.1"):
        self.version = version
        self.down = False
        self.calls: list[tuple[str, str]] = []
        self.charts = {
            "bar": {"name": "bar", "title": "DocTypes je Modul", "chart_type": "Bar", "workbook": "wb", "data_query": "dq-bar",
                    "config": json.dumps(BAR_CONFIG), "is_public": 0, "visibility": "Private"},
            "num": {"name": "num", "title": "Anzahl", "chart_type": "Number", "workbook": "wb", "data_query": "dq-num",
                    "config": json.dumps(NUMBER_CONFIG), "is_public": 0, "visibility": "Private"},
            "map": {"name": "map", "title": "Karte", "chart_type": "Map", "workbook": "wb", "data_query": "dq-map",
                    "config": "{}", "is_public": 0, "visibility": "Private"},
            "geheim": {"name": "geheim", "title": "Gehaelter", "chart_type": "Bar", "workbook": "wb", "data_query": "dq-geheim",
                       "config": json.dumps(BAR_CONFIG), "is_public": 0, "visibility": "Private"},
        }
        self.dashboards = {
            "alle": {"name": "alle", "title": "Für alle", "workbook": "wb", "is_public": 0, "visibility": "Everyone",
                     "linked_charts": [{"chart": "bar"}, {"chart": "num"}, {"chart": "map"}], "items": "[]"},
            "privat": {"name": "privat", "title": "Privat", "workbook": "wb", "is_public": 0, "visibility": "Private",
                       "linked_charts": [{"chart": "geheim"}], "items": "[]"},
        }
        self.shares = [{"share_doctype": "Insights Dashboard v3", "share_name": "alle", "everyone": 1, "read": 1}]
        self.data = {
            "dq-bar": {"columns": COLUMNS, "rows": ROWS},
            "dq-num": {"columns": [{"name": "creation", "type": "Date"}, {"name": "count_of_rows", "type": "Integer"}],
                       "rows": [{"creation": "2026-09-01", "count_of_rows": 40}, {"creation": "2026-10-01", "count_of_rows": 50}]},
            "dq-map": {"columns": COLUMNS, "rows": ROWS},
            "dq-geheim": {"columns": COLUMNS, "rows": [{"module": "HR", "count_of_rows": 1}]},
        }

    @staticmethod
    def _matches(row, filters):
        for field, op, value in filters:
            have = row.get(field)
            if op == "=" and str(have) != str(value):
                return False
            if op == "in" and have not in value:
                return False
        return True

    def _list(self, rows, query):
        fields = json.loads(query.get("fields", '["name"]'))
        filters = json.loads(query.get("filters", "[]"))
        return [{f: row.get(f) for f in fields} for row in rows if self._matches(row, filters)]

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        if request.headers.get("authorization") != "token key:geheim":
            return httpx.Response(401, json={"exc_type": "AuthenticationError"})
        path = unquote(request.url.path)
        self.calls.append((request.method, path))
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        body = json.loads(request.content or b"{}") if request.method == "POST" else {}
        if path == "/api/method/frappe.utils.change_log.get_versions":
            return httpx.Response(200, json={"message": {"frappe": {"version": "16.0.0"}, "insights": {"version": self.version}}})
        if path == "/api/resource/Insights Dashboard v3":
            return httpx.Response(200, json={"data": self._list(self.dashboards.values(), query)})
        if path.startswith("/api/resource/Insights Dashboard v3/"):
            doc = self.dashboards.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json={"data": doc}) if doc else httpx.Response(404, json={"exc_type": "DoesNotExistError"})
        if path == "/api/resource/DocShare":
            return httpx.Response(200, json={"data": self._list(self.shares, query)})
        if path == "/api/resource/Insights Chart v3":
            return httpx.Response(200, json={"data": self._list(self.charts.values(), query)})
        if path.startswith("/api/resource/Insights Chart v3/"):
            doc = self.charts.get(path.rsplit("/", 1)[1])
            return httpx.Response(200, json={"data": doc}) if doc else httpx.Response(404, json={"exc_type": "DoesNotExistError"})
        if path == "/api/method/run_doc_method":
            assert body["dt"] == "Insights Query v3" and body["method"] == "execute"
            data = self.data[body["dn"]]
            return httpx.Response(200, json={"message": {**data, "rows": data["rows"][: body["args"]["page_size"]]}})
        if path == "/api/method/insights.api.view.get_chart_data":
            if not self.version.startswith("4"):
                return httpx.Response(404, json={"exc_type": "DoesNotExistError"})
            chart = self.charts[body["chart"]]
            data = self.data[chart["data_query"]]
            answer = {"chart": {"name": chart["name"], "title": chart["title"], "chart_type": chart["chart_type"],
                                "config": json.loads(chart["config"])}, **data}
            if chart["chart_type"] == "Number":
                answer["comparison_rows"] = [{"count_of_rows": 25}]
            return httpx.Response(200, json={"message": answer})
        if path == "/api/method/insights.api.view.download_chart_rows":
            return httpx.Response(200, content=b"module,count_of_rows\r\nCore,105\r\n", headers={"content-type": "text/csv"})
        return httpx.Response(404, json={"exc_type": "DoesNotExistError", "exception": f"unbekannt: {path}"})


@pytest.fixture(autouse=True)
def frisch(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    cache.clear()


@pytest.fixture
def site(monkeypatch):
    fake = FakeInsights()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def site4(monkeypatch):
    fake = FakeInsights("4.0.0-dev")
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def welt(db):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    anna = User.objects.create_user("anna", password=PASSWORD)
    # Die einzige Verbindung `frappe` gilt als die des Moduls (`current_connection`).
    Connection.objects.create(kind="frappe", label="Frappe", url="https://frappe.example", secret="geheim",
                              options={"api_key": "key", "public_url": "https://frappe.example"})
    # Der Administrator hat freigegeben, was das Team sieht - auch `geheim`, das in Insights privat ist.
    settings = InsightsSettings.load()
    settings.released = ["bar", "num", "map", "geheim"]
    settings.save()
    return {"admin": admin, "anna": anna}


@pytest.fixture
def admin(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    return client


# --- Diagramme fuer alle -------------------------------------------------------------------------


def test_nur_was_fuer_alle_freigegeben_ist(admin, site):
    charts = admin.get("/api/kpi/insights/charts").json()
    names = {c["name"]: c for c in charts["charts"]}
    assert set(names) == {"bar", "num", "map"}, "das private Dashboard bleibt draussen"
    assert names["bar"]["dashboards"] == ["alle"]
    assert names["map"]["supported"] is False and names["bar"]["supported"] is True
    assert names["bar"]["url"] == "https://frappe.example/insights/workbook/wb/chart/bar"
    dashboards = admin.get("/api/kpi/insights/dashboards").json()["dashboards"]
    assert [(d["name"], d["visibility"]) for d in dashboards] == [("alle", "Everyone")]
    assert dashboards[0]["url"] == "https://frappe.example/insights/dashboards/alle"


def test_oeffentlich_zaehlt_auch(admin, site):
    site.dashboards["privat"]["is_public"] = 1
    assert {c["name"] for c in admin.get("/api/kpi/insights/charts").json()["charts"]} >= {"geheim"}


def test_daten_normalisiert_insights_3(admin, site):
    data = admin.get("/api/kpi/insights/chart/bar/data").json()
    assert data["chart_type"] == "Bar" and data["supported"] is True
    assert data["config"] == {"x": "module", "y": ["count_of_rows"], "stack": False, "area": False, "x_type": "String"}
    assert data["rows"] == ROWS and data["truncated"] is False
    assert data["url"].startswith("https://frappe.example/")
    assert ("POST", "/api/method/run_doc_method") in site.calls
    number = admin.get("/api/kpi/insights/chart/num/data").json()
    assert number["config"]["columns"] == [{"column": "count_of_rows", "value": 50, "previous": 40, "prefix": "", "suffix": " Stk.",
                                           "decimal": None, "shorten": False}]
    assert number["rows"] == [{"creation": "2026-10-01", "count_of_rows": 50}], "die Kennzahl ist die letzte Zeile"


def test_daten_ueber_die_view_api_insights_4(admin, site4):
    data = admin.get("/api/kpi/insights/chart/bar/data?dashboard=alle&filters=%7B%22jahr%22%3A2026%7D").json()
    assert data["config"]["x"] == "module" and data["rows"] == ROWS
    assert ("POST", "/api/method/insights.api.view.get_chart_data") in site4.calls
    assert ("POST", "/api/method/run_doc_method") not in site4.calls
    number = admin.get("/api/kpi/insights/chart/num/data").json()
    assert number["config"]["columns"][0]["previous"] == 25, "der Vergleich kommt aus `comparison_rows`"


def test_fremdes_dashboard_wird_nicht_geroutet(admin, site4):
    """Ein Dashboard, auf dem das Diagramm nicht liegt, geht nicht mit - sonst filterte ein privates."""
    admin.get("/api/kpi/insights/chart/bar/data?dashboard=privat")
    sent = [c for c in site4.calls if c[1].endswith("get_chart_data")]
    assert sent, "gefragt wurde trotzdem"
    # Der Rumpf des letzten Aufrufs traegt kein Dashboard - das pruefen wir ueber den Zwischenspeicher-Schluessel:
    # dieselbe Anfrage ohne `dashboard` wird nicht noch einmal gestellt.
    admin.get("/api/kpi/insights/chart/bar/data")
    assert len([c for c in site4.calls if c[1].endswith("get_chart_data")]) == 1


def test_privates_und_unbekanntes_diagramm_sind_404(admin, site):
    assert admin.get("/api/kpi/insights/chart/geheim/data").status_code == 404
    assert admin.get("/api/kpi/insights/chart/gibtsnicht/data").status_code == 404
    assert admin.get("/api/kpi/insights/chart/geheim/csv").status_code == 404


def test_fehler_ohne_interna(admin, site):
    site.down = True
    response = admin.get("/api/kpi/insights/charts")
    assert response.status_code == 502
    assert "frappe.example" not in response.json()["detail"] and "ConnectError" not in response.json()["detail"]


def test_filter_muessen_json_objekt_sein(admin, site):
    assert admin.get("/api/kpi/insights/chart/bar/data?filters=%5B1%5D").status_code == 400


def test_zwischenspeicher_60_sekunden(admin, site):
    admin.get("/api/kpi/insights/chart/bar/data")
    admin.get("/api/kpi/insights/chart/bar/data")
    assert len([c for c in site.calls if c[1] == "/api/method/run_doc_method"]) == 1


# --- CSV nur mit Recht --------------------------------------------------------------------------


def test_csv_nur_mit_recht_und_protokolliert(client, welt, site, settings):
    from core.backend.registry.rights import read_rights, with_entry, write_rights

    stored = read_rights(settings.DATA_DIR)
    write_rights(settings.DATA_DIR, with_entry(stored, "users", "anna", {"kpi.access"}))  # ohne core.export
    assert client.login(username="anna", password=PASSWORD)
    response = client.get("/api/kpi/insights/chart/bar/csv")
    assert response.status_code in (403, 404), "ohne core.export (oder ohne Freigabe von KPI) keine Datei"
    client.logout()
    assert client.login(username="chefin", password=PASSWORD)
    response = client.get("/api/kpi/insights/chart/bar/csv")
    assert response.status_code == 200 and response["Content-Type"].startswith("text/csv")
    assert response.content.decode("utf-8-sig").splitlines() == ["module,count_of_rows", "Core,105", "Desk,67"]
    export = EventRecord.objects.filter(kind="core.export").first()
    assert export and export.properties["kind"] == "kpi.insights.csv" and export.properties["rows"] == 2
    data = client.get("/api/kpi/insights/chart/bar/data").json()
    assert data["can_export"] is True


def test_csv_ueber_download_chart_rows_insights_4(admin, site4):
    response = admin.get("/api/kpi/insights/chart/bar/csv")
    assert response.status_code == 200 and response.content.decode("utf-8-sig").startswith("module,count_of_rows")
    assert ("POST", "/api/method/insights.api.view.download_chart_rows") in site4.calls


def test_csv_kennt_keine_formeln():
    out = to_csv([{"name": "a", "type": "String"}, {"name": "n", "type": "Integer"}], [{"a": "=1+1", "n": -3}]).decode("utf-8-sig")
    assert out.splitlines()[1] == "'=1+1,-3"


# --- Normalisieren ohne Netz --------------------------------------------------------------------


def test_normalize_faellt_auf_spaltentypen_zurueck():
    """Nennt die Konfiguration Spalten, die es nicht gibt (Pivot), zaehlt der Typ der Spalte."""
    chart = {"name": "x", "title": "Pivot", "chart_type": "Line", "config": {"x_axis": {"dimension": {"dimension_name": "weg"}}}}
    columns = [{"name": "monat", "type": "Date"}, {"name": "a", "type": "Integer"}, {"name": "b", "type": "Decimal"}]
    data = normalize(chart, columns, [{"monat": "2026-01-01", "a": 1, "b": 2.5}] * 3, 2)
    assert data["config"]["x"] == "monat" and data["config"]["y"] == ["a", "b"] and data["config"]["x_type"] == "Date"
    assert len(data["rows"]) == 2 and data["truncated"] is True
    donut = normalize({"chart_type": "Donut", "config": "{}"}, columns, [], 10)
    assert donut["config"]["label"] == "monat" and donut["config"]["value"] == "a"
    table = normalize({"chart_type": "Table"}, columns, [], 10)
    assert table["config"] == {"columns": ["monat", "a", "b"]}
    assert normalize({"chart_type": "Sankey"}, columns, [], 10)["supported"] is False


# --- Warnungen per Webhook ----------------------------------------------------------------------


def alert_payload(title="Offene Rechnungen", **context):
    return {"version": 1, "event": "insights_alert", "message": "<p>12 Rechnungen <b>offen</b></p>",
            "context": {"alert": title, "query": "Rechnungen", "count": 12, "rows": [{"name": "SINV-1", "total": 100}],
                        "truncated": False, "triggered_at": "2026-10-26 08:00:00", **context}}


def test_warnung_wird_ereignis(client, db, settings, django_capture_on_commit_callbacks):
    assert "kpi.insights.alert" in EVENTS and EVENTS["kpi.insights.alert"].module == "kpi.insights"
    secret = InsightsSettings.load().webhook_secret
    assert secret.startswith("ins_")
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                               HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    event = EventRecord.objects.filter(kind="kpi.insights.alert").first()
    assert event and event.properties["title"] == "Offene Rechnungen"
    assert event.properties["message"] == "12 Rechnungen offen", "Auszeichnung wird Text"
    assert event.properties["count"] == 12 and event.properties["rows"] == [{"name": "SINV-1", "total": "100"}]
    state = InsightsSettings.load()
    assert state.alerts_received == 1 and state.last_alert_title == "Offene Rechnungen" and state.last_alert_at


def test_warnung_ohne_oder_mit_falschem_geheimnis(client, db):
    secret = InsightsSettings.load().webhook_secret
    assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json").status_code == 401
    assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                       HTTP_AUTHORIZATION="Bearer ins_falsch").status_code == 401
    assert client.post("/api/kpi/insights/alert", data="kein json", content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 400
    assert client.post("/api/kpi/insights/alert", data=json.dumps({"message": "ohne Titel"}), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 400
    assert not EventRecord.objects.filter(kind="kpi.insights.alert").exists()
    assert InsightsSettings.load().last_error, "ein kaputter Rumpf steht auf der Seite"


def test_warnung_mit_bremse(client, db):
    from . import api

    secret = InsightsSettings.load().webhook_secret
    for _ in range(api.ALERTS_PER_MINUTE):
        assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 200
    assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 429


def test_einstellungen_nur_admin_mit_sitzung(client, welt, site):
    assert client.login(username="anna", password=PASSWORD)
    assert client.get("/api/kpi/insights/settings").status_code in (403, 404)
    assert client.put("/api/kpi/insights/settings/charts", data=json.dumps({"released": ["bar"]}),
                      content_type="application/json").status_code in (403, 404)
    client.logout()
    assert client.login(username="chefin", password=PASSWORD)
    data = client.get("/api/kpi/insights/settings").json()
    assert data["webhook_url"].endswith("/api/kpi/insights/alert") and data["secret"] == "", "das Geheimnis nur auf Wunsch"
    assert data["version"] == 3 and data["insights_url"] == "https://frappe.example/insights"
    assert {c["name"]: c["released"] for c in data["charts"]} == {"bar": True, "num": True, "map": True}
    shown = client.post("/api/kpi/insights/settings/secret/show").json()
    assert shown["secret"].startswith("ins_")
    renewed = client.post("/api/kpi/insights/settings/secret").json()
    assert renewed["secret"] != shown["secret"] and InsightsSettings.load().webhook_secret == renewed["secret"]


def test_geheimnis_nur_nach_frischer_anmeldung(admin, site, monkeypatch):
    from core.backend.accounts import reauth

    monkeypatch.setattr(reauth, "is_fresh", lambda request, minutes=0: False)
    assert admin.post("/api/kpi/insights/settings/secret/show").status_code == 403
    assert admin.post("/api/kpi/insights/settings/secret").status_code == 403
    assert admin.get("/api/kpi/insights/settings").status_code == 200, "der Stand ohne Geheimnis braucht keine"


# --- Freigabe durch den Administrator --------------------------------------------------------------


def release(client, names):
    return client.put("/api/kpi/insights/settings/charts", data=json.dumps({"released": names}),
                      content_type="application/json")


def test_nur_freigegebenes_sieht_das_team(admin, site):
    response = release(admin, ["bar"])
    assert response.status_code == 200
    assert {c["name"]: c["released"] for c in response.json()["charts"]} == {"bar": True, "num": False, "map": False}
    assert [c["name"] for c in admin.get("/api/kpi/insights/charts").json()["charts"]] == ["bar"]
    assert admin.get("/api/kpi/insights/chart/num/data").status_code == 404, "nicht freigegeben"
    assert admin.get("/api/kpi/insights/chart/num/csv").status_code == 404
    dashboards = admin.get("/api/kpi/insights/dashboards").json()["dashboards"]
    assert [(d["name"], d["charts"]) for d in dashboards] == [("alle", ["bar"])]
    release(admin, [])
    assert admin.get("/api/kpi/insights/charts").json()["charts"] == []
    assert admin.get("/api/kpi/insights/dashboards").json()["dashboards"] == [], "ohne Diagramm kein Dashboard"


def test_freigabe_nur_was_in_insights_fuer_alle_frei_ist(admin, site):
    """Ein privates Diagramm laesst sich nicht freigeben - auch nicht mit seinem Namen."""
    data = release(admin, ["bar", "geheim", "gibtsnicht"]).json()
    assert InsightsSettings.load().released == ["bar"]
    assert "geheim" not in {c["name"] for c in data["charts"]}
    assert release(admin, "bar").status_code == 400
    assert release(admin, [1, 2]).status_code == 400


def test_freigabe_folgt_insights(admin, site):
    """Nimmt Insights die Freigabe fuer alle zurueck, ist das Diagramm weg - auch wenn es freigegeben war."""
    assert admin.get("/api/kpi/insights/chart/bar/data").status_code == 200
    site.shares.clear()
    cache.clear()
    assert admin.get("/api/kpi/insights/chart/bar/data").status_code == 404


def test_gesamtfrist(admin, site, monkeypatch):
    """Ist die Frist um, fragt die WebSuite nicht weiter - und sagt es ohne Interna."""
    from . import insights as draht

    monkeypatch.setattr(draht, "DEADLINE", 0)
    response = admin.get("/api/kpi/insights/charts")
    assert response.status_code == 502 and "frappe.example" not in response.json()["detail"]
    assert not site.calls, "kein Aufruf nach Ablauf der Frist"


# --- Aus heisst aus ------------------------------------------------------------------------------


@pytest.mark.parametrize("aus", ["kpi.insights", "kpi"])
def test_aus_heisst_aus(client, welt, site, settings, aus):
    """Ist die Erweiterung oder ihr Modul aus: kein Endpunkt, kein Webhook, kein Ereignis, kein Netz."""
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({aus})))
    assert client.login(username="chefin", password=PASSWORD)
    assert client.get("/api/kpi/insights/charts").status_code == 404
    assert client.get("/api/kpi/insights/chart/bar/data").status_code == 404
    assert client.get("/api/kpi/insights/settings").status_code == 404
    secret = InsightsSettings.load().webhook_secret
    assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 404
    assert not EventRecord.objects.filter(kind="kpi.insights.alert").exists()
    assert not site.calls, "kein Aufruf nach Frappe"
    from modules.frappe.public import required_apps

    assert "kpi.insights" not in required_apps()


def test_csv_aus_insights_4_ohne_formeln(admin, site4, monkeypatch):
    """Die Datei aus `download_chart_rows` geht durch denselben Formel-Schutz wie die selbst gebaute."""
    original = site4.handler

    def mit_formel(request):
        if request.url.path == "/api/method/insights.api.view.download_chart_rows":
            return httpx.Response(200, content=b'=HYPERLINK("x"),count\r\n"=cmd|\' /C calc\'!A0",-3\r\n@SUM(A1),+1\r\n',
                                  headers={"content-type": "text/csv"})
        return original(request)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(mit_formel))
    response = admin.get("/api/kpi/insights/chart/bar/csv")
    assert response.status_code == 200
    lines = response.content.decode("utf-8-sig").splitlines()
    assert lines[0].startswith("\"'=HYPERLINK") and lines[1] == "'=cmd|' /C calc'!A0,-3"
    assert lines[2] == "'@SUM(A1),+1"


def test_kopfzeile_ohne_formeln():
    out = to_csv([{"name": "=1+1", "type": "String"}], [{"=1+1": "x"}]).decode("utf-8-sig")
    assert out.splitlines()[0] == "'=1+1"


def test_webhook_adresse_aus_der_konfiguration(client, welt, site, settings):
    """Die Adresse fuer Insights kommt aus `MODULSTACK_PUBLIC_URL`, nie aus dem Host der Anfrage."""
    settings.MODULSTACK_PUBLIC_URL = "https://websuite.example"
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "anders.example"]
    assert client.login(username="chefin", password=PASSWORD)
    data = client.get("/api/kpi/insights/settings", HTTP_HOST="anders.example").json()
    assert data["webhook_url"] == "https://websuite.example/api/kpi/insights/alert"


def test_bremse_vor_dem_geheimnis(client, db):
    """Falsche Geheimnisse zaehlen auch - Raten wird gebremst."""
    from . import api

    InsightsSettings.load()
    for _ in range(api.ALERTS_PER_MINUTE):
        assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                           HTTP_AUTHORIZATION="Bearer falsch").status_code == 401
    assert client.post("/api/kpi/insights/alert", data=json.dumps(alert_payload()), content_type="application/json",
                       HTTP_AUTHORIZATION="Bearer falsch").status_code == 429
