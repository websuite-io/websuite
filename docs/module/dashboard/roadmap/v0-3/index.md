# Dashboard 0.3 — Dashboard als YAML, Widgets wie in Glance

**Status:** ✅ fertig (Beta) — gebaut am 26.10.2026, als Version 0.3.0 gezählt am 30.10.2026 (vorher stand
`module.json` noch auf 0.1.2). Die Nextcloud-Widgets sind noch auf einer echten Nextcloud zu prüfen (unten).

## Neu in dieser Version

- **Neu:** **Dashboard als Datei:** Unter „Seite“ das ganze Dashboard oder eine Seite als `dashboard.yaml` herunterladen und auf einer anderen Instanz wieder einlesen – mit Vorschau, was übernommen wird.
- **Neu:** **Als Text bearbeiten:** Das Dashboard als YAML bearbeiten; ein Fehler nennt Zeile und Grund.
- **Neu:** **Umzug von Glance:** Eine `glance.yml` übernehmen – bekannte Widgets werden die passenden der WebSuite.
- **Neu:** **Neue Widgets:** Deck-Aufgaben, Kalender, Lesezeichen-Gruppen, Dienste, Wetter, Neuigkeiten (RSS) und Uhr mit weiteren Zeitzonen.

### Backend

- **Neu:** **Prüfung am Server:** Jede gespeicherte Anordnung prüft der Server auf Form und Grenzen (20 Seiten, 60 Widgets, 256 KB, keine `javascript:`-Adressen) – auf jedem Weg.

Gewünscht am 26.10.2026: Viele nutzen heute [Glance](https://github.com/glanceapp/glance)
(YAML-basiert) als Startseite. Das Dashboard der WebSuite soll sich ebenso als Text beschreiben
lassen — vor allem, um es von einer Instanz in eine andere mitzunehmen —, und die nützlichen
Widgets von Glance bekommen, besonders die Aufgaben aus Nextcloud Deck.

## Dashboard als YAML

Ein eigenes Format, angelehnt an Glance, damit es sich vertraut liest — aber mit den Widgets der
WebSuite. Beispiel:

```yaml
version: 1
pages:
  - name: Übersicht
    widgets:
      - type: deck.tasks          # Modul.Widget, wie im Katalog
        size: wide                # small · wide · tall · large
        title: Meine Aufgaben (Deck)
        board: Team
      - type: dashboard.bookmarks
        size: large
        title: Arbeit
        groups:
          - title: Buchhaltung
            links:
              - { title: Buchhaltungsdienst, url: "https://buchhaltung.example.org" }
              - { title: Bank, url: "https://bank.example.org" }
      - type: dashboard.monitor
        title: Dienste
        sites:
          - { title: Nextcloud, url: "https://cloud.example.org" }
```

| Punkt | Aufwand | Status |
|---|---|---|
| **Exportieren**: das Dashboard (alle Seiten oder eine) als `.yaml` herunterladen; Geheimnisse (Schlüssel, Passwörter in Widget-Einstellungen) kommen nie hinein, nur ihre Namen | ½ Tag |✅ |
| **Importieren**: Datei wählen oder einfügen → Vorschau (welche Seiten, welche Widgets, was fehlt) → ersetzen oder als neue Seiten anhängen; unbekannte Widget-Typen und Widgets von Modulen, die nicht installiert sind, werden gemeldet und übersprungen | 1 Tag |✅ |
| **Bearbeiten als Text**: unter „Bearbeiten“ ein Reiter „YAML“ mit Prüfung beim Speichern (Zeile und Grund des Fehlers) | ½ Tag |✅ |
| **Glance-Datei übernehmen** (`glance.yml`): Seiten und Spalten werden Seiten, bekannte Widgets werden die passenden der WebSuite (Tabelle unten), der Rest steht im Bericht — kein Muss, aber ein schneller Umzug | 1 Tag |✅ |
| Prüfen: im Browser je Widget nach `configSchema` (nur bekannte Felder, Geheimnisse nie im Export, Adressen über `safeHref`); am Server für jeden Weg (`pre_save` an `ModuleSettings`) Form und Grenzen — 20 Seiten, 60 Widgets, 256 KB, keine `javascript:`/`data:`-Adressen. Die Prüfung je Widget am Server braucht ein Schema im Backend (Core-Punkt, offen) | ½ Tag | 🚧 |

## Widgets aus Glance

Was Glance kann und wie es in der WebSuite heißt. Daten holt immer der Server (über den
ausgehenden Client des Core), nie der Browser direkt — so gibt es keine Schlüssel im Browser und
keine Anfragen an fremde Seiten aus der Seite heraus.

| Glance | WebSuite | Quelle | Status |
|---|---|---|---|
| (custom-api / Extension für Deck) | **Deck-Aufgaben** `dashboard.nextcloud.deck` (Erweiterung `dashboard.nextcloud`): Karten eines Boards, wahlweise nur die mir zugewiesenen, nach Fälligkeit; Klick öffnet die Karte in Nextcloud | Nextcloud Deck über die Verbindung `nextcloud` | ✅ |
| `calendar` | **Kalender** `dashboard.calendar.month` (Erweiterung `dashboard.calendar`): Monat mit heute, Termine aus Nextcloud mit Punkt am Tag | CalDAV der Verbindung `nextcloud` | ✅ |
| `bookmarks` | **Lesezeichen** `dashboard.links.bookmarks` (Erweiterung `dashboard.links`): Gruppen mit Überschrift und Links in 1–3 Spalten | Einstellungen des Widgets | ✅ |
| `monitor` | **Dienste** `dashboard.web.monitor` (Erweiterung `dashboard.web`): Punkt mit Tooltip und Antwortzeit; interne Adressen nur mit Freigabe eines Admins | HTTP-Abfrage vom Server (`public_only`); Uptime Kuma als Quelle später | ✅ |
| `server-stats` | **Server** | gibt es (`dashboard.system`, `libreworkspace.server`) | ✅ |
| `weather` | **Wetter** `dashboard.web.weather`: jetzt und Stundenbalken | Open-Meteo (ohne Schlüssel) | ✅ |
| `markets` | **Kurse**: Aktien, ETF, Krypto mit Verlauf | Quelle klären (Glance nutzt Yahoo Finance, ohne offizielle Schnittstelle) | ○ später |
| `rss` | **Neuigkeiten** `dashboard.web.rss` aus RSS/Atom (höchstens 10 Feeds, 2 MB) | Feed-Adressen | ✅ |
| `clock` | **Uhr** `dashboard.clock` mit weiteren Zeitzonen | im Browser | ✅ |
| `search` | **Suche** (eigene Suche der WebSuite oder Suchmaschine) | — | ○ |
| `iframe` | **Eingebettete Seite** (nur Adressen, die ein Admin freigibt) | — | ○ |
| `docker-containers` | **Container** des Servers | über Libre Workspace | ○ später |
| `releases`, `repository` | **Versionen** von Projekten (Forgejo, GitHub) | — | ○ später |
| `html`, `custom-api` mit Vorlagen | — | eigenes HTML und Vorlagen aus der Datei widersprechen den Regeln (kein `{@html}`); stattdessen gezielte Widgets | ✗ |
| `videos`, `reddit`, `hacker-news`, `twitch` | — | nicht für die Arbeit | ✗ |

## Sicherheit

- Adressen in Widgets (Dienste, RSS, Lesezeichen) gehen als Links durch `safeHref`; Abfragen
  vom Server durch den ausgehenden Client. Interne Adressen (LAN) für „Dienste“ nur, wenn ein
  Admin sie freigibt — sonst wäre das Dashboard ein Weg ins interne Netz.
- Der Import prüft wie jede andere Eingabe; eine Datei aus einer anderen Instanz kann keine
  Verbindungen, Schlüssel oder Rechte mitbringen.

**Freigabe:** Deck-Aufgaben und Kalender lesen mit dem Nextcloud-Benutzer der Verbindung. Darum
sehen Boards und Kalender zuerst nur Admins; unter Einstellungen → Verbindungen gibt ein Admin
einzelne Boards und Kalender für alle Konten frei (seit 26.10.2026, Sicherheits-Review). Später:
Verbindungen je Konto (Core 1.3.2).

**Auf einer echten Nextcloud prüfen:** Kartenlink (`/apps/deck/board/{b}/card/{c}`), Felder der
Karten (`duedate`, `done`, `archived`, `assignedUsers`), ob die Nextcloud-`uid` dem Anmeldenamen
entspricht, CalDAV mit `<c:expand>` für Serientermine, Nextcloud in einem Unterpfad.

