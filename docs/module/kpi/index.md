# KPI

**Aktuelle Version:** v0.2.0 (Beta)

Auswertungen über alles, was in der WebSuite geschieht — **zusammengeklickt, nicht programmiert**.
Grundlage ist der [Ereignisspeicher](../../roadmap/v1-3/ereignisspeicher.md) des Core: jedes
Ereignis der Module, der angebundenen Apps (ERPNext) und Ausfälle. Gewünscht am 22.10.2026.

## Bausteine

| Baustein | Was er rechnet | Beispiel |
|---|---|---|
| **Zeitreihe** | Anzahl, Summe, Schnitt je Tag/Woche/Monat, gruppiert nach Eigenschaft | Anrufe pro Tag je Team; Ausfälle je App pro Woche |
| **Trichter** | Art A → B → C je Bezug im Zeitfenster, mit Quote je Stufe | Lead → Termin → Angebot → Auftrag |
| **Liegezeit** | Zeit zwischen Art A und Art B je Bezug: Schnitt, Median, längste | Wie lange liegt ein Teil auf dem Posten? Angebot bis Auftrag |
| **Häufigkeit** | Wie oft je Bezug, Verteilung, Spitzen | Wie oft wird Artikel X nachgekauft? Wo entstehen Engpässe? |
| **Liste** | Ereignisse gefiltert, mit Absprung zum Bezug | Protokoll der Ausfälle; alles zu Artikel X |

Jede Auswertung hat Filter auf Quelle, Art, Zeitraum und jede Eigenschaft. Gespeichert wird sie
mit Namen und erscheint im Modul; **auf das Dashboard legen ist optional** (als Widget).

## Vorlagen

Für den Anfang eine fertige Auswertung je eingeschaltetem Modul (`backend/templates.py`), danach
frei veränderbar: Vertriebstrichter (CRM: Lead → Quali-Call → Mehrwert-Call → Closing-Call →
Kunde), erste Antwort und Zeit bis zur Lösung (Tickets), Ausfälle der Apps (Libre Workspace) und
der Webseiten, Aufgaben, die scheitern (Core).

## Rechte

Ergebnisse sieht man zusammengefasst (Team, Ablauf, Lager). Aufschlüsseln nach einzelnen Personen
geht nur mit dem Recht „KPI nach Personen“. Die eigene Spur sieht jede Person in der
[Zeiterfassung](../zeiterfassung/index.md).

## Erweiterung: Frappe Insights

`kpi.insights` (seit [0.2](roadmap/v0-2/index.md), Beta) holt Diagramme und Kennzahlen aus
[Frappe Insights](../frappe/index.md) über die Verbindung des Moduls Frappe und zeichnet sie selbst.
Geschaltet und eingestellt unter **KPI → Einstellungen**:

| Was | Wo |
|---|---|
| Freigabe: welche Diagramme das Team sieht — nur solche, die in Insights für alle frei sind | KPI → Einstellungen → „Diagramme aus Insights“ |
| Alle freigegebenen Diagramme, je Dashboard eine Seite, „In Insights öffnen“, CSV (mit „Daten exportieren“) | Seitenleiste von KPI → „Frappe Insights“ (`/kpi/insights`) |
| Widgets „Insights-Diagramm“ (Bar, Line, Area, Row, Donut, Funnel, Table) und „Insights-Kennzahl“ (Number mit Vergleich) | Dashboard; im YAML `type: kpi.insights.chart` bzw. `kpi.insights.number` mit `chart: <Name>` |
| Warnungen aus Insights (Kanal Webhook) als Ereignis `kpi.insights.alert` | Adresse und Geheimnis unter KPI → Einstellungen → „Warnungen aus Insights“ |

Antworten von Insights liegen 60 Sekunden im Zwischenspeicher; alle Aufrufe einer Anfrage haben
zusammen höchstens 20 Sekunden. Fehler nennen nie Einzelheiten von Frappe.

[Roadmap](roadmap/index.md)
