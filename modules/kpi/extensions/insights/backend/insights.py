"""
Der Draht zu Frappe Insights - ueber den `FrappeClient` des Moduls Frappe (der Weg nach aussen des
Core), immer mit dem Schluessel der Verbindung `frappe`.

Zwei Fassungen von Insights, geprueft am 26.10.2026 am Quellcode (`frappe/insights`):

- **Insights 4** (Zweig `develop`, `insights.api.view`): `get_chart_data` und `download_chart_rows`
  rechnen ein Diagramm unter seinen eigenen Rechten; die Sichtbarkeit steht als `visibility`
  (Private · Roles · Everyone · Public) am Dashboard und am Diagramm.
- **Insights 3.15** (Zweig `version-3`, die Instanz heute): kein `insights.api.view`. Die Daten eines
  Diagramms liefert die Abfrage, die es aus seiner Konfiguration bildet (`data_query`), ueber
  `run_doc_method` → `execute`. „Alle“ heisst: Dashboard oder Workbook sind mit der Organisation
  geteilt (*DocShare* mit `everyone`); „Oeffentlich“: `is_public`. Filter eines Dashboards gibt es
  auf diesem Weg nicht (sie werden erst in Insights 4 serverseitig geroutet).

Wessen Rechte gelten: die WebSuite fragt mit dem Schluessel des Dienstes. Darum zwei Schranken:
in Frage kommen nur Diagramme, die in Insights fuer alle (oder oeffentlich) freigegeben sind - was
jedes Teammitglied dort ohnehin saehe -, und davon zeigt die WebSuite nur, was ein Administrator in
den Einstellungen freigibt (`released`). Antworten liegen 60 s im Zwischenspeicher, je Diagramm und
Filter, nicht je Konto. Alle Aufrufe einer Anfrage zusammen haben eine Gesamtfrist (`DEADLINE`).

Nach draussen geht nie ein Text von Frappe: `InsightsError` traegt nur Status und unseren Satz;
Einzelheiten stehen im Protokoll.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import time
from urllib.parse import quote

from django.core.cache import cache

from core.backend.i18n import tr
from modules.frappe.public import Denied, FrappeError, NotConfigured, NotFound, Rejected, Unreachable, frappe_client

log = logging.getLogger(__name__)

MODULE = "kpi.insights"
CACHE_SECONDS = 60
#: So lange hoechstens alle Aufrufe nach Frappe fuer eine Anfrage zusammen (Sekunden).
DEADLINE = 20
#: So viele Zeilen hoechstens ins Widget - ein Diagramm auf dem Dashboard, keine Tabelle zum Blaettern.
MAX_ROWS = 500
#: So viele Zeilen hoechstens in eine CSV-Datei (Insights 3.15; Insights 4 liefert die Datei selbst).
EXPORT_ROWS = 5000
#: Was die WebSuite selbst zeichnet; alles andere (Map, Sankey, Heatmap, Bubble) nur „In Insights oeffnen“.
SUPPORTED = ("Bar", "Line", "Area", "Row", "Donut", "Funnel", "Number", "Table")
NUMERIC = ("Integer", "Decimal")
VISIBLE = ("Everyone", "Public")
DASHBOARD, CHART, QUERY = "Insights Dashboard v3", "Insights Chart v3", "Insights Query v3"


class InsightsError(Exception):
    """Ein Fehler mit HTTP-Status und einem Satz fuer Menschen - ohne Einzelheiten von Frappe."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _translate(error: FrappeError) -> InsightsError:
    log.warning("Frappe Insights: %s: %s", type(error).__name__, error)
    if isinstance(error, NotConfigured):
        return InsightsError(409, tr("Frappe Insights ist nicht eingerichtet – unter Einstellungen → Frappe eine Verbindung wählen."))
    if isinstance(error, Unreachable):
        return InsightsError(502, tr("Frappe Insights antwortet nicht."))
    if isinstance(error, Denied):
        return InsightsError(502, tr("Frappe Insights lehnt die Verbindung ab – API-Schlüssel und Rechte prüfen."))
    if isinstance(error, NotFound):
        return InsightsError(404, tr("Dieses Diagramm gibt es in Insights nicht oder es ist nicht für alle freigegeben."))
    return InsightsError(502, tr("Frappe Insights konnte das Diagramm nicht rechnen."))


def _json(value, default):
    if isinstance(value, (dict, list)):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return json.loads(value)
        except ValueError:
            return default
    return default


def _name(entry, *keys) -> str:
    """`dimension_name`/`measure_name` einer Konfiguration - oder `column_name`; leer, wenn nichts da ist."""
    if not isinstance(entry, dict):
        return ""
    for key in keys:
        if entry.get(key):
            return str(entry[key])
    return ""


class Insights:
    def __init__(self, client, released: set[str] | frozenset[str] | None = None):
        self.client = client
        #: Was ein Administrator freigegeben hat - `None` heisst: alle in Frage kommenden (nur fuer die
        #: Einstellungen, wo er die Auswahl trifft).
        self.released = None if released is None else frozenset(released)

    @classmethod
    def for_module(cls, released: set[str] | frozenset[str] | None = None, *, deadline: float | None = None) -> "Insights":
        try:
            client = frappe_client(purpose=MODULE)
        except FrappeError as error:
            raise _translate(error) from error
        client.deadline = time.monotonic() + (DEADLINE if deadline is None else deadline)
        return cls(client, released)

    # --- Zwischenspeicher ---------------------------------------------------------------

    def _cached(self, kind: str, compute, *parts):
        raw = json.dumps([self.client.base, kind, *parts], sort_keys=True, default=str)
        key = f"kpi.insights:{hashlib.sha256(raw.encode()).hexdigest()}"
        found = cache.get(key)
        if found is not None:
            return found
        try:
            value = compute()
        except FrappeError as error:
            raise _translate(error) from error
        cache.set(key, value, CACHE_SECONDS)
        return value

    # --- Die Fassung -----------------------------------------------------------------------

    def version(self) -> int:
        """Die Hauptversion von Insights auf der Site - 0, wenn die App fehlt."""
        def compute():
            for app in self.client.installed_apps():
                if app["name"] == "insights":
                    head = str(app.get("version") or "").split(".")[0]
                    return int(head) if head.isdigit() else 0
            return 0
        return self._cached("version", compute)

    @property
    def view_api(self) -> bool:
        """Insights 4: `insights.api.view` mit `visibility`."""
        return self.version() >= 4

    # --- Adressen ------------------------------------------------------------------------------

    def home_url(self) -> str:
        return self.client.page("/insights")

    def dashboard_url(self, name: str) -> str:
        return self.client.page(f"/insights/dashboards/{quote(str(name), safe='')}")

    def chart_url(self, workbook: str, name: str) -> str:
        if not workbook:
            return self.home_url()
        return self.client.page(f"/insights/workbook/{quote(str(workbook), safe='')}/chart/{quote(str(name), safe='')}")

    # --- Was fuer alle freigegeben ist --------------------------------------------------------

    def dashboards(self) -> list[dict]:
        """`[{name, title, workbook, visibility, url}]` - nur Dashboards, die alle sehen duerfen."""
        return self._cached("dashboards", self._dashboards)

    def _dashboards(self) -> list[dict]:
        rows: list[dict] = []
        if self.view_api:
            found = self.client.list(DASHBOARD, fields=("name", "title", "workbook", "visibility", "modified"),
                                     filters=[["visibility", "in", list(VISIBLE)]], order_by="title asc")
            for row in found:
                rows.append({"name": str(row["name"]), "title": str(row.get("title") or row["name"]),
                             "workbook": str(row.get("workbook") or ""), "visibility": str(row.get("visibility") or "")})
        else:
            shared = self._shared_everyone()
            for row in self.client.list(DASHBOARD, fields=("name", "title", "workbook", "is_public", "modified"),
                                        order_by="title asc"):
                name, workbook = str(row["name"]), str(row.get("workbook") or "")
                if row.get("is_public"):
                    visibility = "Public"
                elif (DASHBOARD, name) in shared or ("Insights Workbook", workbook) in shared:
                    visibility = "Everyone"
                else:
                    continue
                rows.append({"name": name, "title": str(row.get("title") or name), "workbook": workbook,
                             "visibility": visibility})
        for row in rows:
            row["url"] = self.dashboard_url(row["name"])
        return rows

    def _shared_everyone(self) -> set[tuple[str, str]]:
        """Insights 3.15: was mit der Organisation geteilt ist - `{(DocType, Name)}`."""
        found = self.client.list("DocShare", fields=("share_doctype", "share_name"),
                                 filters=[["everyone", "=", 1], ["read", "=", 1],
                                          ["share_doctype", "in", [DASHBOARD, CHART, "Insights Workbook"]]])
        return {(str(row.get("share_doctype")), str(row.get("share_name"))) for row in found}

    def candidates(self) -> list[dict]:
        """`[{name, title, chart_type, workbook, dashboards, supported, url}]` - was in Insights fuer alle frei ist."""
        return self._cached("charts", self._charts)

    def charts(self) -> list[dict]:
        """Die Diagramme, die die WebSuite zeigt: fuer alle frei und vom Administrator freigegeben."""
        return [c for c in self.candidates() if self.released is None or c["name"] in self.released]

    def released_dashboards(self) -> list[dict]:
        """Die Dashboards, auf denen mindestens ein freigegebenes Diagramm liegt - mit ihren Diagrammen."""
        charts = self.charts()
        out = []
        for dashboard in self.dashboards():
            names = [c["name"] for c in charts if dashboard["name"] in c["dashboards"]]
            if names:
                out.append({**dashboard, "charts": names})
        return out

    def _charts(self) -> list[dict]:
        on_dashboards: dict[str, list[str]] = {}
        for dashboard in self._dashboards():
            doc = self.client.get(DASHBOARD, dashboard["name"], missing_ok=True) or {}
            names = [str(row.get("chart")) for row in doc.get("linked_charts") or [] if isinstance(row, dict) and row.get("chart")]
            if not names:
                names = [str(item.get("chart")) for item in _json(doc.get("items"), [])
                         if isinstance(item, dict) and item.get("type") == "chart" and item.get("chart")]
            for name in names:
                on_dashboards.setdefault(name, []).append(dashboard["name"])
        if self.view_api:
            own = self.client.list(CHART, fields=("name",), filters=[["visibility", "in", list(VISIBLE)]])
        else:
            shared = self._shared_everyone()
            own = [{"name": name} for kind, name in shared if kind == CHART]
            own += self.client.list(CHART, fields=("name",), filters=[["is_public", "=", 1]])
        names = sorted({*on_dashboards, *(str(row["name"]) for row in own)})
        if not names:
            return []
        charts = []
        for row in self.client.list(CHART, fields=("name", "title", "chart_type", "workbook"),
                                    filters=[["name", "in", names]], order_by="title asc"):
            name = str(row["name"])
            chart_type = str(row.get("chart_type") or "")
            charts.append({"name": name, "title": str(row.get("title") or name), "chart_type": chart_type,
                           "workbook": str(row.get("workbook") or ""), "dashboards": on_dashboards.get(name, []),
                           "supported": chart_type in SUPPORTED, "url": self.chart_url(str(row.get("workbook") or ""), name)})
        return charts

    def allowed(self, name: str) -> dict:
        """Das Diagramm aus der Liste der freigegebenen - sonst 404, gleich ob es fehlt oder nicht frei ist."""
        for chart in self.charts():
            if chart["name"] == name:
                return chart
        raise InsightsError(404, tr("Dieses Diagramm gibt es in Insights nicht oder es ist nicht für alle freigegeben."))

    # --- Die Daten eines Diagramms -----------------------------------------------------------

    def chart_data(self, name: str, dashboard: str = "", filters: dict | None = None) -> dict:
        """Spalten, Zeilen und die Konfiguration, normalisiert fuer unsere Diagramme (`normalize`)."""
        chart = self.allowed(name)
        if dashboard and dashboard not in chart["dashboards"]:
            dashboard = ""
        return self._cached("data", lambda: self._chart_data(chart, dashboard, filters or {}, MAX_ROWS),
                            name, dashboard, filters or {})

    def _chart_data(self, chart: dict, dashboard: str, filters: dict, limit: int) -> dict:
        if self.view_api:
            body = {"chart": chart["name"], "dashboard": dashboard or None, "filters": filters or None}
            answer = self.client.post_method("insights.api.view.get_chart_data", body) or {}
            if not isinstance(answer, dict):
                raise Rejected("keine Antwort")
            if answer.get("errors"):
                raise Rejected(str(answer["errors"])[:200])
            doc = answer.get("chart") or {}
            doc = {**chart, **doc} if isinstance(doc, dict) else chart
            return normalize(doc, answer.get("columns") or [], answer.get("rows") or [], limit,
                             comparison_rows=answer.get("comparison_rows"))
        doc = self.client.get(CHART, chart["name"])
        data_query = str(doc.get("data_query") or "")
        if not data_query:
            raise Rejected("ohne data_query")
        answer = self.client.post_method("run_doc_method", {
            "dt": QUERY, "dn": data_query, "method": "execute", "args": {"page_size": limit},
        }) or {}
        if not isinstance(answer, dict):
            raise Rejected("keine Antwort")
        return normalize(doc, answer.get("columns") or [], answer.get("rows") or [], limit)

    def csv(self, name: str, dashboard: str = "", filters: dict | None = None) -> bytes:
        """Alle Zeilen hinter dem Diagramm als CSV - `download_chart_rows` (Insights 4) oder selbst gebaut."""
        chart = self.allowed(name)
        if dashboard and dashboard not in chart["dashboards"]:
            dashboard = ""
        try:
            if self.view_api:
                body = {"chart": chart["name"], "dashboard": dashboard or None, "filters": filters or None, "format": "csv"}
                response = self.client.post_method("insights.api.view.download_chart_rows", body, raw=True)
                return clean_csv(response.content)
            data = self._chart_data(chart, dashboard, filters or {}, EXPORT_ROWS)
        except FrappeError as error:
            raise _translate(error) from error
        return to_csv(data["columns"], data["rows"])


def normalize(chart: dict, columns: list, rows: list, limit: int, *, comparison_rows=None) -> dict:
    """
    Was unser Frontend zeichnet: `columns` `[{name, type}]`, `rows` und je Diagrammart die Achsen
    (`config`): Bar/Line/Area/Row `x`, `y[]`; Donut/Funnel `label`, `value`; Number `columns[]`
    mit Vorsatz, Nachsatz, Stellen und Vergleich; Table alle Spalten. Nennt die Konfiguration eine
    Spalte, die es im Ergebnis nicht gibt (Pivot, umbenannt), gilt: erste nicht-numerische Spalte als
    Achse, alle numerischen als Werte.
    """
    chart_type = str(chart.get("chart_type") or "")
    config = _json(chart.get("config"), {})
    cols = [{"name": str(c.get("name")), "type": str(c.get("type") or "String")} for c in columns
            if isinstance(c, dict) and c.get("name") and not c.get("hidden")]
    names = [c["name"] for c in cols]
    numeric = [c["name"] for c in cols if c["type"] in NUMERIC]
    other = [n for n in names if n not in numeric]
    rows = [r for r in rows if isinstance(r, dict)]
    out = {
        "name": str(chart.get("name") or ""), "title": str(chart.get("title") or chart.get("name") or ""),
        "chart_type": chart_type, "supported": chart_type in SUPPORTED,
        "columns": cols, "rows": rows[:limit], "truncated": len(rows) > limit, "config": {},
    }
    if chart_type in ("Bar", "Line", "Area", "Row"):
        x = _name((config.get("x_axis") or {}).get("dimension"), "dimension_name", "column_name")
        if x not in names:
            x = other[0] if other else (names[0] if names else "")
        y_axis = config.get("y_axis") or {}
        ys = [_name(s.get("measure"), "measure_name", "column_name") for s in y_axis.get("series") or [] if isinstance(s, dict)]
        ys = [y for y in ys if y in names and y != x] or [n for n in numeric if n != x] or [n for n in names if n != x]
        out["config"] = {"x": x, "y": ys, "stack": bool(y_axis.get("stack")),
                         "area": chart_type == "Area" or bool(y_axis.get("show_area")),
                         "x_type": next((c["type"] for c in cols if c["name"] == x), "String")}
    elif chart_type in ("Donut", "Funnel"):
        label = _name(config.get("label_column"), "dimension_name", "column_name")
        value = _name(config.get("value_column"), "measure_name", "column_name")
        if label not in names:
            label = other[0] if other else (names[0] if names else "")
        if value not in names or value == label:
            value = next((n for n in numeric if n != label), next((n for n in names if n != label), ""))
        out["config"] = {"label": label, "value": value, "max_slices": int(config.get("max_slices") or 0) or None}
    elif chart_type == "Number":
        wanted = [_name(m, "measure_name", "column_name") for m in config.get("number_columns") or [] if isinstance(m, dict)]
        wanted = [w for w in wanted if w in names] or numeric[:1] or names[:1]
        options = [o for o in config.get("number_column_options") or [] if isinstance(o, dict)]
        values = []
        previous = comparison_rows if isinstance(comparison_rows, list) and comparison_rows else None
        for index, column in enumerate(wanted):
            option = options[index] if index < len(options) else {}
            current = rows[-1].get(column) if rows else None
            before = None
            if config.get("comparison"):
                if previous and isinstance(previous[-1], dict):
                    before = previous[-1].get(column)
                elif len(rows) > 1:
                    before = rows[-2].get(column)
            values.append({
                "column": column, "value": current, "previous": before,
                "prefix": str(option.get("prefix") or config.get("prefix") or ""),
                "suffix": str(option.get("suffix") or config.get("suffix") or ""),
                "decimal": _int(option.get("decimal", config.get("decimal"))),
                "shorten": bool(option.get("shorten_numbers", config.get("shorten_numbers"))),
            })
        out["config"] = {"columns": values, "better": "down" if config.get("negative_is_better") else "up",
                         "comparison": bool(config.get("comparison"))}
        out["rows"] = rows[-1:] if rows else []
    else:
        out["config"] = {"columns": names}
    return out


def _int(value) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def to_csv(columns: list[dict], rows: list[dict]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    names = [c["name"] for c in columns]
    writer.writerow([_cell(name) for name in names])
    for row in rows:
        writer.writerow([_cell(row.get(name)) for name in names])
    return buffer.getvalue().encode("utf-8-sig")


def clean_csv(raw: bytes) -> bytes:
    """
    Eine CSV aus Insights (`download_chart_rows`) gelesen und neu geschrieben - jede Zelle durch
    denselben Formel-Schutz (`_cell`) wie die selbst gebaute; UTF-8 mit BOM wie `to_csv`.
    """
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for row in csv.reader(io.StringIO(text, newline="")):
        writer.writerow([_cell(cell) for cell in row])
    return buffer.getvalue().encode("utf-8-sig")


def _cell(value):
    """Zellen, die eine Tabellenkalkulation nicht als Formel liest (`=`, `+`, `-`, `@`, Tab, CR)."""
    if value is None:
        return ""
    text = str(value)
    if text[:1] in ("=", "+", "-", "@", "\t", "\r") and not _is_number(text):
        return "'" + text
    return text


def _is_number(text: str) -> bool:
    try:
        float(text)
        return True
    except ValueError:
        return False
