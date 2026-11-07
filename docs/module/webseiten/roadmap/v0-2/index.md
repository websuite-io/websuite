# Webseiten 0.2 — Besucher aus Umami

**Status:** ✅ fertig (19.10.2026). Braucht [Webseiten 0.1](../v0-1/index.md), Core 1.3
([Zeitpläne für Module](../../../../roadmap/v1-3/index.md#zeitpläne-für-module)) und ein selbst
gehostetes Umami ab Version 2.18.

## Neu in dieser Version

- **Neu:** **Besucher aus Umami:** Besucher aus Umami auf jeder Seite: Besucher, Besuche, Seitenaufrufe, Absprungrate und Verweildauer im gewählten Zeitraum, mit Veränderung zum Zeitraum davor.
- **Neu:** **Besucher je Tag:** Besucher je Tag als Diagramm und die beliebtesten Seiten, Quellen, Kampagnen, Länder, Geräte und Ereignisse.
- **Neu:** **Besucher in der Übersicht:** in der Übersicht die Spalten „Besucher heute“ und „Besucher 7 Tage“; im Widget die Besucher aller Seiten.
- **Neu:** **Besucher-Kennung:** das Plugin gibt eine Besucher-Kennung an Umami und ans Formular – für den Weg des Leads in den Kampagnen.

| Punkt | Status |
|---|---|
| Verbindungsart `umami` (Adresse, API-Schlüssel) mit Prüfung; listet die Websites in Umami | ✅ |
| Je Seite die passende Umami-Website wählen (Vorschlag über die Domain) | ✅ |
| Kennzahlen je Seite und Tag holen und speichern, die letzten Tage jedes Mal neu | ✅ (stündlich, die letzten 14 Tage neu, 90 Tage gespeichert) |
| Übersicht: Spalten „Besucher heute“, „Besucher 7 Tage“ mit Veränderung zur Vorwoche | ✅ |
| Detailseite: Zeitraum wählen, Verlauf als Diagramm, Tabellen je Gruppe (unten), Link zu Umami für Echtzeit | ✅ |
| Alle Seiten zusammen: Besucher, Seitenaufrufe, Quellen über alle Seiten | 🚧 Besucher gesamt im Widget ✅; eigene Ansicht über alle Seiten offen |
| Widgets fürs Dashboard: Besucher je Seite, Besucher gesamt | 🚧 Besucher gesamt im Widget „Webseiten“ ✅; Widget je Seite offen |
| Im Plugin: die Besucher-Kennung von Umami ans OpnForm-Formular (aus 0.1 hierher gerückt) | ✅ |
| Für andere Module über `public/`: Kennzahlen je Seite, Zeitraum und UTM-Kampagne (für die [Kampagnen](../../../kampagnen/index.md)) und die Verbindung zu Umami | ✅ |

## Welche Kennzahlen

| Gruppe | Kennzahlen |
|---|---|
| Besuch | Besucher, Besuche, Seitenaufrufe, Absprungrate, Verweildauer |
| Herkunft | Verweisende Seiten, Quellen, UTM-Kampagnen, Kanäle |
| Inhalt | Seiten, Einstiegs- und Ausstiegsseiten, Titel |
| Ort und Technik | Länder, Regionen, Geräte, Browser, Betriebssysteme, Bildschirme, Sprachen |
| Ereignisse | eigene Ereignisse, z. B. „Formular abgeschickt“, „Termin gebucht“ |

Echtzeit („jetzt auf der Seite“) zeigt Umami selbst besser; hier steht ein Link dorthin.

**Fertig, wenn** jede WordPress-Seite neben ihrem Status ihre Besucherzahlen aus Umami zeigt und die
Detailseite alle Kennzahlen im gewählten Zeitraum hat.

✅ **Erledigt** (19.10.2026):

- **Geprüft im Code von Umami 3.4:** API-Schlüssel `umami_…` als Bearer (selbst gehostet, nicht im
  Cloud-Modus); `/api/websites`, `/stats` (Zahlen plus `comparison`; Umami 2 noch `value`/`prev`
  je Kennzahl — beides wird gelesen), `/pageviews?unit=day`, `/metrics?type=` mit `[{x, y}]`.
  Die Besucher-Kennung aus `umami.identify()` heisst dort `distinctId` — Grundlage für
  [Kampagnen 0.4](../../../kampagnen/roadmap/v0-4/index.md).
- `umami.py` (Client, Vorschlag nach Domain, Prüfung), Modell `WebsiteDay`, Felder für heute,
  7 Tage und Vorwoche an der Seite; Aufgabe `webseiten.umami` stündlich; „Jetzt prüfen“ holt
  auch die Besucher.
- Detailseite mit `VisitorsSection`, `VisitorChart` (eine Reihe, Farbe `chart-1`, Tooltip je
  Tag) und `MetricCard` je Gruppe, die für sich lädt.
- Verbindungsauswahl des Core hat eine eigene Beschriftung bekommen (`label`), weil im
  Formular zwei nebeneinander stehen.
- Tests: Umami als erfundenes Netz in `backend/test_webseiten.py`; noch nicht gegen ein echtes
  Umami geprüft.

