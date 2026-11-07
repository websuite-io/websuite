# KPI 0.2 — Frappe Insights als Anbieter

**Status:** 🚧 Beta (27.10.2026, gegen ein nachgebautes Frappe Insights 3.15 und 4 getestet).
Gewünscht am 26.10.2026: Frappe Insights gehört zu den Kennzahlen, nicht als eigene App daneben. Braucht Core 1.3 und [Frappe 0.1](../../../frappe/roadmap/v0-1/index.md)
(Instanz, Verbindung `frappe`, Anmeldung über `modulstack_base`).

Das Modul KPI wertet heute den Ereignisspeicher der WebSuite aus (Zeitreihe, Trichter, Liegezeit
…). Frappe Insights wertet die Daten in Frappe aus: ERPNext, Frappe HR, Frappe CRM, Helpdesk,
Lending, dazu eigene Datenbanken. Beides gehört an einen Ort.

**Als Erweiterung `kpi.insights`** ([Grundsatz](../../../../konzept/erweiterungen.md)), in den
Einstellungen von KPI geschaltet. Sie meldet beim Modul `frappe` die App `insights` an
(`require_apps`). Ohne die Erweiterung arbeitet KPI wie bisher allein.

## Neu in dieser Version

- **Neu:** **Frappe Insights:** Frappe Insights in KPI: Unter KPI → Einstellungen schalten Sie die Erweiterung „Frappe Insights“ ein und wählen, welche Diagramme aus Insights Ihr Team sieht. Zur Wahl stehen nur Diagramme, die in Insights für alle freigegeben sind.
- **Neu:** **Diagramme in der Seitenleiste:** In der Seitenleiste von KPI steht „Frappe Insights“ mit allen freigegebenen Diagrammen und je Dashboard einer Seite – gezeichnet von der WebSuite, mit „In Insights öffnen“ und CSV-Download (mit dem Recht „Daten exportieren“).
- **Neu:** **Widgets für Insights:** Widgets „Insights-Diagramm“ und „Insights-Kennzahl“ für das Dashboard, auch im YAML (`type: kpi.insights.chart`, `chart: <Name>`).
- **Neu:** **Warnungen aus Insights:** Warnungen aus Insights (Kanal Webhook) kommen als Ereignis „Warnung aus Frappe Insights“ an – für Automationen und Benachrichtigungen. Adresse und Geheimnis stehen unter KPI → Einstellungen.
- **Neu:** **Kennzahlen je Unternehmen:** Wer zu mehreren Unternehmen gehört, sieht in jeder Auswertung die Zahlen des oben gewählten Unternehmens; unter „Alle“ alle eigenen, und „Aufteilen nach Unternehmen“ zeigt sie nebeneinander. Ereignisse fremder Unternehmen erscheinen nie.
- **Neu:** **Einstellungen für KPI:** KPI hat eine Einstellungsseite (KPI → Einstellungen) mit den Erweiterungen des Moduls.

### Backend

- **Geändert:** **Ohne Leads:** Seit [CRM 0.9](../../../crm/roadmap/v0-9/index.md) zählt der Vertriebstrichter Organisationen (`crm.organization.*`); Auswertungen auf `crm.lead.*` laufen bis CRM 1.0 über den Alias des CRM weiter.

## Was Insights für Widgets hergibt

Geprüft am 26.10.2026 am Quellcode (`frappe/insights`, Stand 24.10.2026, Insights v3):

| Insights | Was es ist | Für die WebSuite |
|---|---|---|
| **Diagramme** (`Insights Chart v3`) | je Diagramm eine Abfrage; Arten Bar, Line, Area, Row, Donut, Funnel, Number (Kennzahl), Table, Map, Sankey, Heatmap | Widget **„Insights-Diagramm“**: Daten über `insights.api.view.get_chart_data` (Zeilen und Spalten), gezeichnet mit den Diagrammen der WebSuite — Bar, Line, Area, Row, Donut, Funnel, Table; Map, Sankey, Heatmap als „In Insights öffnen“ |
| **Kennzahl** (Number) | eine Zahl, auf Wunsch mit Vergleich | Widget **„Insights-Kennzahl“** mit dem Baustein `Stat` (Wert, Veränderung, Ton) |
| **Dashboards** (`Insights Dashboard v3`) | Diagramme mit Filtern; Sichtbarkeit Privat · Rollen · Alle · Öffentlich | in der Liste der Auswertungen von KPI; Filter des Dashboards gehen mit (`filters`); ganz einbetten nur als Link, nicht als iFrame (iFrame bräuchte „Öffentlich“, also ohne Anmeldung) |
| **Lesen** | `get_dashboard`, `get_chart`, `get_chart_data`, `get_chart_count`, `download_chart_rows` (CSV) — Rechte über `resolve_for_read`, ein Diagramm läuft unter seinem Besitzer oder dem Leser („Run as owner“) | der Server der WebSuite fragt mit der Verbindung `frappe`; CSV-Download als Knopf am Widget |
| **Warnungen** (`Insights Alert`) | Bedingung auf einer Abfrage, Zeitplan (auch Cron), Kanal E-Mail, Telegram oder **Webhook** | Webhook an die WebSuite → Benachrichtigung oder Auslöser in [Automationen](../../../automationen/index.md) |
| **Datenquellen** | MySQL/MariaDB, PostgreSQL, DuckDB, BigQuery, Dateien | der Ereignisspeicher der WebSuite als lesende Quelle (PostgreSQL, eigener Benutzer nur mit Lesen) |

**Wessen Rechte gelten:** Fragt die WebSuite mit einem Schlüssel des Dienstes, sähe jedes
Teammitglied, was dieser Dienst sehen darf. Darum zuerst nur Diagramme mit Sichtbarkeit „Alle“ (oder
„Öffentlich“) auswählbar; je Konto die eigenen Rechte, sobald die Anmeldung über `modulstack_base`
steht ([Frappe 0.1](../../../frappe/roadmap/v0-1/index.md)). Dazu gibt ein Administrator unter
KPI → Einstellungen frei, welche dieser Diagramme die WebSuite zeigt — zwei Schranken: „Alle“ in
Insights und die Freigabe hier.

**Im YAML des Dashboards** ([Dashboard 0.3](../../../dashboard/roadmap/v0-3/index.md)):
`type: kpi.insights.chart` mit `chart: <Name>` (und optional `dashboard`, `filters`).

| Punkt | Aufwand | Status |
|---|---|---|
| Erweiterung `kpi.insights`: Verbindung `frappe`, App `insights` nachinstallieren, Einstellungsseite (Stand, wer darf, „In Insights öffnen“) | 1 Tag | ✅ (Nachinstallieren übernimmt das Modul Frappe aus `require_apps`, [Frappe 0.2](../../../frappe/roadmap/v0-2/index.md)) |
| Dashboards und Abfragen aus Insights in der Liste der Auswertungen von KPI, mit „In Insights öffnen“ | ½ Tag | ✅ |
| Widgets „Insights-Diagramm“ und „Insights-Kennzahl“ (Daten über `get_chart_data`, eigene Darstellung, CSV-Download, Filter des Dashboards); auswählbar zuerst nur „Alle“/„Öffentlich“ | 1½ Tage | ✅ |
| Warnungen aus Insights per Webhook als Benachrichtigung oder Auslöser in Automationen | ½ Tag | ✅ |
| Ereignisse der WebSuite als Datenquelle in Insights (lesender Zugang auf den Ereignisspeicher, nur die Spalten, die KPI freigibt) | 1 Tag | ○ |
| Gegen eine echte Instanz prüfen (Insights 3.15 auf `websuite-frappe:16`, Insights 4 sobald veröffentlicht): Antworten von `run_doc_method`/`get_chart_data`, Freigaben über DocShare | ½ Tag | ○ |
| Sicherheits-Review 27.10.2026: CSV aus Insights 4 durch denselben Formel-Schutz (auch die Kopfzeile), Adresse des Webhooks aus der Konfiguration statt aus der Anfrage, Bremse vor der Prüfung des Geheimnisses | ½ Tag | ✅ |
| Je Konto die eigenen Rechte in Insights (Anmeldung über `modulstack_base`) statt Schlüssel des Dienstes | 1 Tag | ○ |

Erledigt: 27.10.2026 — Erweiterung `kpi.insights` (`modules/kpi/extensions/insights/`, `depends_on: frappe`):

- **Draht:** `insights.py` fragt über `frappe_client` aus `public/` des Moduls Frappe (meldet
  `require_apps("kpi.insights", ["insights"])`). Insights 4 über `insights.api.view.get_chart_data` und
  `download_chart_rows`, Insights 3.15 über `run_doc_method` → `execute` der Abfrage des Diagramms.
  Neu im Client des Moduls Frappe: `post_method` (JSON-Rumpf) und eine **Gesamtfrist** (`deadline`)
  über alle Aufrufe einer Anfrage — für Insights 20 Sekunden. Antworten 60 Sekunden im
  Zwischenspeicher, je Diagramm und Filter.
- **Rechte:** In Frage kommen nur Diagramme mit Sichtbarkeit „Alle“/„Öffentlich“ (Insights 4) bzw.
  geteilt mit allen oder öffentlich (Insights 3.15); davon zeigt die WebSuite nur, was ein
  Administrator freigibt (`InsightsSettings.released`, Migration `0002_freigabe`). Alles andere ist
  404 — gleich ob es fehlt, privat oder nicht freigegeben ist; ein Dashboard, auf dem das Diagramm
  nicht liegt, geht nicht mit. Die Seite sieht, wer KPI öffnen darf (Freigabe je Modul); CSV nur mit
  `core.export`, protokolliert.
- **API:** `GET /api/kpi/insights/charts`, `/dashboards`, `/chart/{name}/data`, `/chart/{name}/csv`;
  Einstellungen unter `/api/kpi/insights/settings` nur mit Sitzung und als Administrator, das
  Geheimnis zeigen oder erneuern nur frisch angemeldet. Damit `/api/kpi/insights/…` frei bleibt,
  nimmt das Modul für eigene Auswertungen nur noch UUIDs an (`{uuid:insight_id}`).
- **Warnungen:** `POST /api/kpi/insights/alert` öffentlich mit `Authorization: Bearer <Geheimnis>`
  (`compare_digest`), Bremse 30/min je Adresse, Rumpf begrenzt, Auszeichnung wird Text, höchstens
  20 Zeilen; Ereignis `kpi.insights.alert`. Eingetragen in `ANONYMOUS` des Sicherheitsvertrags.
- **Oberfläche:** Einstellungsseite von KPI (`/kpi/einstellungen`, `<ModuleExtensions module="kpi">`,
  Platz `kpi.settings`); Seiten `/kpi/insights` und `/kpi/insights/<Dashboard>` mit Einträgen in der
  Seitenleiste (`sideGroups`); Widgets `kpi.insights.chart` und `kpi.insights.number`. Fremde
  Adressen nur über `safeWebUrl`.
- **Aus heißt aus:** Router, Webhook, Ereignis, Seiten, Widgets und `require_apps` tragen
  `kpi.insights`; abgeschaltet (Erweiterung oder Modul) antwortet alles 404 und nichts geht nach
  Frappe (`test_insights.py`).

**Grenze:** Geprüft nur gegen ein nachgebautes Insights (`FakeInsights` im Test), nicht gegen eine
laufende Instanz. Filter eines Dashboards wirken erst mit Insights 4.

## Je Unternehmen (Core 1.3.5, Stufe 6)

Erledigt: 28.10.2026. Jedes Ereignis trägt sein Unternehmen (`EventRecord.company`, aus `company_id`
der Daten); `/api/kpi/query`, `/api/kpi/insights/<id>` und `/api/kpi/kinds` rechnen nur über die
Unternehmen, die das Konto gerade sieht (Umschalter, `X-Company`; fremd: 403) und über Ereignisse
ohne Unternehmen (System, gemeinsame Daten). Dieselbe gespeicherte Auswertung zeigt so jedem seine
Zahlen; Widgets auf dem Dashboard rechnen über dieselben Endpunkte. Im Baukasten unter „Alle“:
„Aufteilen nach Unternehmen“ (Feld `company`).
