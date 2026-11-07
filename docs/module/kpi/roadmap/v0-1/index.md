# KPI 0.1 — Auswertungen zusammenklicken

## Neu in dieser Version

- **Neu:** **Neue App KPI:** App „KPI“ – Auswertungen über alles, was in der WebSuite geschieht, zusammenklicken: Zeitreihe, Trichter, Liegezeit, Häufigkeit und Liste, mit Vorschau bei jeder Änderung.
- **Neu:** **Vorlagen zum Start:** Vorlagen für den Anfang – Vertriebstrichter, erste Antwort und Lösung bei Tickets, Ausfälle der Apps und Webseiten, Aufgaben, die scheitern.
- **Neu:** **Auswertungen teilen:** Auswertungen speichern und im Team teilen; wahlweise als Widget aufs Dashboard legen.
- **Neu:** **Auswertung nach Personen:** Nach Personen aufschlüsseln nur mit dem Recht „KPI nach Personen“.

**Status:** ✅ fertig. Gewünscht am 22.10.2026. Braucht Core 1.3
([Ereignisspeicher](../../../../roadmap/v1-3/ereignisspeicher.md), dort „Lesen für das Modul KPI“).

| Punkt | Aufwand | Status |
|---|---|---|
| Modul `kpi` (App): Seitenleiste mit den gespeicherten Auswertungen, „Neue Auswertung“ | ½ Tag | ✅ |
| Baukasten: Quelle und Art wählen (aus dem, was im Speicher steht), Zeitraum, Filter auf Eigenschaften, Gruppierung | 2–3 Tage | ✅ |
| Bausteine Zeitreihe, Trichter, Liegezeit, Häufigkeit, Liste — Diagramme mit den Bausteinen des Core ([dataviz](../../../../frontend/designrichtlinie.md)) | 4–5 Tage | ✅ |
| Auswertung speichern, teilen im Team, als Widget aufs Dashboard legen (optional) | 1 Tag | ✅ |
| Rechte: „KPI sehen“, „KPI nach Personen“ (Einstellungen → Gruppen); ohne zweites nur Zusammenfassungen | ½ Tag | ✅ |
| Vorlagen: Vertriebstrichter (CRM), Ausfälle je App, Reaktionszeit der Tickets | ½ Tag | ✅ |

**Fertig, wenn** sich ohne Programmieren ein Trichter Lead → Termin → Kunde, eine Zeitreihe der
Ausfälle und eine Liegezeit zusammenklicken, speichern und wahlweise aufs Dashboard legen lassen.

✅ **Erledigt** (22.10.2026): Modul `modules/kpi/` (App, nur mit Zugang; Tabelle `kpi_insight`).
Gerechnet wird im Core (`platform/event_query.py`), das Modul speichert nur die Auswertung
(`POST /api/kpi/query`, `/api/kpi/insights`). Baukasten mit Vorschau, die nach jeder Änderung
neu rechnet; Diagramme in der geprüften Farbfolge `--series-1..8` mit Legende, Tooltip und
Tabellenansicht. „KPI sehen“ ist der Zugang zum Modul (Einstellungen → Gruppen), „KPI nach
Personen“ das Recht `kpi.people` — ohne es lehnt der Server Aufteilen und Filtern nach Personen
ab. Widget „Auswertung“ fürs Dashboard, optional. Tests: `modules/kpi/backend/test_kpi.py`.

✅ **Erledigt** (22.10.2026): Vorlagen — `backend/templates.py` (je Vorlage das Modul, dessen
Ereignisse sie auswertet; angeboten nur, wenn es eingeschaltet ist), `GET /api/kpi/templates`,
Reihe „Mit einer Vorlage beginnen“ auf „Neue Auswertung“ und auf der leeren Startseite
(`/kpi/neu?vorlage=<id>`). Test: jede Vorlage rechnet mit dem echten Baukasten (`test_kpi.py`).
