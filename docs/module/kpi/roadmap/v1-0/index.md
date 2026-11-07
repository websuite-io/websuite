# KPI 1.0 — Berichte, die von selbst kommen

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Rechte je Gruppe auf geteilte Einträge,
Prüfung der Sprachen). Davor schließt [0.2](../v0-2/index.md) (Frappe Insights) ab.

**Heute (0.2):** Auswertungen zusammenklicken (Zeitreihe, Trichter, Liegezeit, Häufigkeit,
Liste) über den Ereignisspeicher, Vorlagen je Modul, aufs Dashboard; Frappe Insights als
Erweiterung. Nur Administratoren, 7 Tests für den Kern. Bleibt bewusst länger Beta: der
Ereignisspeicher füllt sich erst, und die Fragen der Nutzer kennen wir noch nicht.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Vergleich und Ziel:** Vorperiode daneben, Zielwert mit Ampel; Schwelle löst Ereignis aus (Automationen) | 1½ Tage | ○ |
| **Export:** jede Auswertung als CSV und Bild; Definition als JSON mitnehmen und einspielen | 1 Tag | ○ |
| **Bericht per Mail:** Auswahl von Auswertungen wöchentlich oder monatlich an eine Gruppe (PDF oder Bilder in der Mail) | 2 Tage | ○ |
| **Ordner und Suche** für viele Auswertungen | ½ Tag | ○ |
| **Für Nicht-Administratoren:** Recht „KPI: ansehen“, geteilte Auswertungen je Gruppe; Daten nur aus Modulen, die das Konto lesen darf | 1½ Tage | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`kpi.insights`** (gibt es) — Frappe Insights | — | ✅ vorhanden |
| **`kpi.metabase`**: Dashboards aus Metabase einbetten, für Kunden, die es schon haben | 1½ Tage | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Tests:** jeder Baustein mit festen Ereignissen (Grenzen der Zeiträume, Zeitzone, leere Daten) | 1½ Tage | ○ |
| **Sicherheit:** Abfragen sehen nur Ereignisse der Module, die das Konto lesen darf; nur das eigene Unternehmen ist erledigt ([Core 1.3.5, Stufe 6](../../../../roadmap/v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen), 28.10.2026) | ½ Tag | 🚧 Unternehmen ✅ |
| **Leistung:** Zeitreihe über 1 Mio. Ereignisse in unter 2 Sekunden (Index, Vorberechnung je Tag) | 1½ Tage | ○ |
| **Handy:** Diagramme bei 390 px lesbar, Bearbeiten erst ab Tablet | ½ Tag | ○ |
| **Barrierefreiheit:** jedes Diagramm auch als Tabelle | ½ Tag | ○ |
| **Doku für Nutzer:** die Bausteine mit je einem Beispiel | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 3 Wochen.

**Fertig, wenn** eine Teamleitung ohne Administratorrechte ihre Auswertung baut, sie jeden Montag
per Mail bekommt und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
