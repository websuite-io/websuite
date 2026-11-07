# Roadmap: Dashboard

**Aktuelle Version:** v0.4.0 (Beta) — steht in
[`modules/dashboard/module.json`](../../../../modules/dashboard/module.json).

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [0.4](v0-4/index.md) | Vorlagen teilen (Core-Baustein „Teilen“), Vorgabe je Gruppe, Vorlagen ohne Beispielzahlen, Zustände der Widgets, Hilfe, Review | 1.3.8 | ✅ fertig (Beta) |
| [1.0](v1-0/index.md) | Startseite je Gruppe vorgeben, keine Beispielzahlen, Seiten teilen — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.3.8 | 🚧 echte Kennzahl, Verlauf, Aktivität ✅, Hinweise in allen Widgets ✅, 30 Widgets gemessen ✅ |
| [0.3](v0-3/index.md) | Dashboard als YAML exportieren, importieren und als Text bearbeiten; Glance-Datei übernehmen; Widgets wie in Glance: Deck-Aufgaben, Kalender, Lesezeichen-Gruppen, Dienste, Wetter, RSS | 1.3 | ✅ fertig (Beta, 0.3.0) |
| 0.2 | Echte Quellen statt Beispieldaten; Vorlagen je Gruppe; Kacheln aus Libre Workspace übernehmen ([WebSuite](../../../roadmap/v1-3/websuite.md)); [Erweiterungen](#erweiterungen) | 1.3 (Rollen und Gruppen, [Apps](../../../roadmap/v1-3/apps.md), [Erweiterungen im Modul](../../../roadmap/v1-3/index.md#erweiterungen-im-modul)) | 🚧 Kacheln aus Libre Workspace ✅, Erweiterungen ✅ |
| 0.1.2 | „Hinzufügen“: Link, App installieren (Store als Fenster), Widget | 1.0.2 | ✅ fertig |
| 0.1.1 | App- und Link-Kacheln öffnen im Fenster ([Desktop 0.1](../../desktop/roadmap/v0-1/index.md#kacheln-des-dashboards-im-fenster)) | 1.0.2 (Fensterarten) | ✅ fertig |
| [0.1](v0-1/index.md) | Die Übersicht als Modul, mit Widget-System, Bearbeiten, Seiten | 1.0.1 (System-Module, Steckplatz `home`, Widgets) | ✅ fertig |

✅ fertig · 🚧 in Arbeit · ○ geplant

## Erweiterungen

✅ **Erledigt:** 21.10.2026 — Beispiel-Widgets und Serverüberwachung sind Erweiterungen
([Grundsatz](../../../konzept/erweiterungen.md)).

- `dashboard.beispiele`: Kennzahl, Verlauf, Aktivität mit erfundenen Zahlen; bringt `layerchart`
  mit. Kommen echte Quellen (oben), melden die Module ihre Widgets selbst.
- `dashboard.system`: Server und Dienste mit `/api/dashboard/system` (Adresse unverändert).
- `dashboard.zahlen` (30.10.2026, [1.0](v1-0/index.md#echte-zahlen-aus-dem-ereignisspeicher)):
  Kennzahl, Verlauf und Aktivität mit echten Werten aus dem Ereignisspeicher.
- Gespeicherte Seiten behalten ihre Widgets (`widgetMoves`), die Vorlagen nennen die neuen Kennungen.

## Entscheidungen, die noch fallen müssen

- **Vorlagen für alle:** Soll ein Administrator eine Anordnung als Vorgabe für neue Konten
  festlegen können? Heute startet jedes Konto mit der Vorlage „Übersicht“.
- **Aktionen mit Folgen** (Dienste starten, Skripte auf dem Server ausführen): erst, wenn es
  dafür Endpunkte mit Berechtigung und Protokoll gibt — das Dashboard selbst führt nichts aus.

## Englisch

Gewünscht am 18. Oktober 2026: Der Core ist seit 1.3 auf Deutsch und Englisch
([zwei Sprachen](../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)), dieses Modul noch nicht. Kommt mit der nächsten Version des
Moduls. Die Texte der Widgets und der Anordnung kommen in `frontend/messages.ts` und mit `messages` in `register()`. Wie es geht: [Sprachen](../../../frontend/sprachen.md).
