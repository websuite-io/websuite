# Roadmap: Desktop

**Aktuelle Version:** v1.0.0 (Release) — steht in
[`modules/desktop/module.json`](../../../../modules/desktop/module.json).

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in der [Roadmap von modulstack.app](../../../roadmap/index.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [1.0](v1-0/index.md) | Verlässlich: 0.4, Tastenkürzel, Fenster barrierefrei, Tests der Fensterlogik; dazu „Einbetten verboten“ sofort erkennen, Browser-Tests, Review, Demo — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.3.8 | ✅ fertig |
| [0.4](v0-4/index.md) | Ladeanzeige bei fremden Seiten, Fensterliste mit Zähler, Fenster je Konto auf dem Server; dazu Tastenkürzel und Fenster barrierefrei | 1.3 | ✅ fertig |
| [0.3](v0-3/index.md) | Links und Support als Erweiterung `desktop.support` ([Grundsatz](../../../konzept/erweiterungen.md)) | 1.3 | ✅ fertig |
| [0.2](v0-2/index.md) | Andocken wie unter Windows: an den Rand ziehen, Leiste mit Layouts, Layouts am Maximieren-Knopf; Texte der Fenster auf Englisch | 1.0.2 | ✅ fertig |
| 0.1.1 | „Support“ ausgeschrieben rechts neben der Taskleiste ([Kopfzeile wie in Nextcloud](../../../roadmap/v1-3/index.md#app-umschalter-wie-in-nextcloud)) | 1.0.2 | ✅ fertig |
| [0.1](v0-1/index.md) | Fenster, Taskleiste in der Kopfzeile, Links und Support; Kacheln öffnen im Fenster | 1.0.2 (Fensterarten, Steckplätze) + Dashboard 0.1.1 | ✅ fertig |

✅ fertig · 🚧 in Arbeit · ○ geplant

## Englisch

✅ Gewünscht am 18. Oktober 2026: Der Core ist seit 1.3 auf Deutsch und Englisch
([zwei Sprachen](../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)). Die Fenster sind
es seit [0.2](v0-2/index.md#texte-der-fenster-auf-deutsch-und-englisch), „Links und Support“ seit
0.3 (eigene `messages` der Erweiterung).

**Erledigt:** mit [0.4](v0-4/index.md) auch Taskleiste, Fensterliste, Tastenkürzel, Ladeanzeige
und die Meldungen des Servers (`backend/messages.py`). Wie es geht: [Sprachen](../../../frontend/sprachen.md).
