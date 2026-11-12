# Dashboard

**Aktuelle Version:** v0.4.0 (Beta)

braucht Core `>=1.3,<2.0` · **Art:** System-Modul · Code in
[`modules/dashboard/`](../../../modules/dashboard/module.json) · im Repository der WebSuite
([ein Repository](../../roadmap/v1-3-9/index.md))

Die Startseite nach der Anmeldung (`/dashboard`): ein Raster aus Widgets, je Konto
angeordnet, auf mehreren Seiten. Ein **System-Modul** — es erscheint nicht als App, sondern
belegt den Steckplatz `home` der Hülle ([Core 1.0.1](../../roadmap/v1-0-1/index.md)). Ohne
das Modul zeigt der Core die Apps als Karten.

Gestaltet nach Raycast und Linear: ruhige Karten mit dünnem Rahmen, eine Kopfzeile je Widget,
Farbe nur für Zustand und Diagramme, alles aus shadcn-svelte und den Tokens des Core.

## Bedienen

- **Hinzufügen** (immer sichtbar), wie im WebSuite-Desktop:
  - *Link hinzufügen* legt eine Link-Kachel an und öffnet gleich ihre Einstellungen. Bricht
    man ab, verschwindet sie wieder.
  - *App installieren* öffnet den [Store](../store/index.md) als Fenster, ohne Desktop als
    Seite. Den Store findet das Dashboard über die Registry (eingeschaltete App `store`),
    nicht über einen Import.
  - *Widget hinzufügen* öffnet den Katalog.
- **Seiten** stehen als Reiter oben. Neue Seiten entstehen im Bearbeitungsmodus über
  **Seite** aus einer Vorlage: *Übersicht*, *Betrieb*, *Kennzahlen*, *Leer* — keine davon zeigt
  Beispielzahlen (seit 0.4) — oder aus einer eigenen bzw. geteilten Vorlage (**Seiten → Vorlagen…**).
- **Suchen** (⌘K / Strg+K): Apps öffnen, Seiten wechseln, Widgets hinzufügen.
- **Bearbeiten** zeigt an jedem Widget einen Griff, ein Menü und eine Ecke:
  - Griff ziehen verschiebt; mit der Tastatur: Griff fokussieren, **Pfeile** schieben,
    **Umschalt+Pfeile** ändern Breite und Höhe. Ein Vorleseprogramm hört, wohin.
  - Ecke ziehen ändert die Grösse in Rasterzellen.
  - Menü: Größe (Klein/Mittel/Groß), Einstellungen, Entfernen.
  - **Widget** öffnet den Katalog, nach Familien gruppiert.
- Gespeichert wird von selbst, eine Dreiviertelsekunde nach der letzten Änderung, **je
  Konto** in den Einstellungen des Moduls — die Sicherung nimmt es mit. Geht das Speichern
  schief, meldet es ein Toast.
- **Vorlagen** (seit 0.4): eine Seite als Vorlage speichern, mit Gruppen teilen (Baustein
  „Teilen“ des Core, lesen oder bearbeiten) und als neue Seite anlegen — siehe unten.
- **Hilfe:** das „?“ in der Kopfzeile führt zu [So geht’s](hilfe.md).

Das Raster hat zwölf Spalten (ab 1024 px), sechs (ab 640 px) und zwei (Handy); Widgets
rücken nach, Lücken gibt es nicht. Am Handy (seit 30.10.2026) zieht der Finger am Griff und an der
Ecke (am Touchgerät mit größerer Fläche), die Seite rollt beim Ziehen am Rand mit, und die Breite kennt
dort nur halb und ganz (`resizedWidth` in `lib/layout.ts`; ganz heißt am Rechner ein mittleres Widget).

## Widgets

| Widget | Familie | Daten | Wer |
|---|---|---|---|
| App | Apps | echt — **eine** App als Kachel, im Katalog je App einzeln („App: CRM“, „App: Nextcloud“) — Module wie [Apps des Systems](../../roadmap/v1-3/apps.md) | alle |
| Apps | Apps | echt — alle Apps des Systems als Raster (eingetragene wie Bitwarden, die Server-Apps von Libre Workspace); ein Punkt, wenn eine nicht läuft | alle |
| Link | Apps | echt — **ein** Verweis als Kachel, intern oder nach außen | alle |
| Heute | Informationen | echt — Begrüßung, Uhrzeit | alle |
| Aufgaben | Informationen | echt — am Konto gespeichert | alle |
| Schnellaktionen | Aktionen | echt — Sicherung, Einstellungen, Module schalten | alle; Schalten nur Administratoren |
| Server | Überwachung | echt — Last, Arbeitsspeicher, Speicherplatz, Laufzeit; Erweiterung *Serverüberwachung* | Administratoren |
| Dienste | Überwachung | echt — API, Datenbank, Module; Erweiterung *Serverüberwachung* | Administratoren |
| Kennzahl | Kennzahlen | echt — wie oft ein Ereignis in 7 oder 30 Tagen geschah, mit Trend; Erweiterung *Kennzahlen und Aktivität* | alle, nur Ereignisse erreichbarer Module |
| Verlauf | Diagramme | echt — ein Ereignis je Tag (14, 30, 90 Tage) als Fläche, Linie, Balken, mit dem Zeitraum davor; Erweiterung *Kennzahlen und Aktivität* | alle, ebenso |
| Aktivität | Informationen | echt — was das eigene Konto zuletzt getan hat; Erweiterung *Kennzahlen und Aktivität* | alle, nur die eigene |
| Kennzahl, Verlauf, Aktivität (Beispiel) | wie oben | **Beispieldaten**; Erweiterung *Beispiel-Widgets* (für die Demo) | alle |
| Zitat des Tages | Informationen | echt; Erweiterung *Zitat des Tages* | alle |
| Fällige Übung | Kennzahlen | echt — aus [Skript](../skript/index.md) | alle |
| Leads | Kennzahlen | echt — aus dem [CRM](../crm/index.md) | alle |

**App- und Link-Kacheln** haben keine Widget-Kopfzeile — die Kachel selbst ist der Klick. Gestaltet wie bei Libre Workspace: das Logo groß in der Mitte, darunter groß der Name, klein die Beschreibung (`AppTile` im Core). Die Apps des Systems — auch die von Libre Workspace — nutzen dieselbe Kachel im selben Widget „App“.
Sie gehen mit der Grösse mit: *flach* (eine Zeile hoch) eine Leiste mit Logo und Name, sonst
Logo und Name mittig, ab drei Zeilen Höhe größer. Jede App
bekommt eine der Diagrammfarben nach ihrem Platz im App-Menü; die Vorlage „Übersicht“ legt
für jede eingeschaltete App eine Kachel an.

Die letzten beiden melden Skript und CRM selbst an; das Dashboard kennt sie nicht. Widgets
mit Beispieldaten tragen das Zeichen „Beispieldaten“ — die Zahlen sind erfunden, aber
gleichbleibend (`extensions/beispiele/frontend/sample.ts`).

**Erweiterungen** ([Grundsatz](../../konzept/erweiterungen.md)): Kennzahlen und Aktivität
(`dashboard.zahlen`, echte Werte aus dem Ereignisspeicher über `/api/dashboard/zahlen`), Beispiel-Widgets
(`dashboard.beispiele`), Serverüberwachung (`dashboard.system`) und Zitat des Tages
(`dashboard.zitat`), seit 26.10.2026 dazu wie in Glance: Deck-Aufgaben (`dashboard.nextcloud`),
Kalender mit Terminen aus Nextcloud (`dashboard.calendar`), Lesezeichen in Gruppen
(`dashboard.links`) sowie Dienste, Wetter und Neuigkeiten (`dashboard.web`) —
[Dashboard 0.3](roadmap/v0-3/index.md). Das Dashboard hat keine eigene Einstellungsseite; geschaltet werden sie unter
Einstellungen → Module. Seit dem 21.10.2026 heißen ihre Widgets `dashboard.beispiele.kpi`,
`dashboard.system.server` usw.; gespeicherte Seiten ziehen über `widgetMoves` um.

**Serverwerte** kommen aus `/api/dashboard/system` (Erweiterung `dashboard.system`), nur aus der Standardbibliothek von Python
(kein `psutil`). Unter macOS verrät das System die Belegung des Arbeitsspeichers nicht; das
Widget schreibt dann „nicht verfügbar“ statt einer Zahl. Unter Linux (Server) steht sie da.

## Aufbau im Code

| Teil | Datei |
|---|---|
| Anmeldung, Katalog | `frontend/module.ts` |
| Seite | `frontend/pages/DashboardHome.svelte` |
| Rahmen jedes Widgets | `frontend/components/WidgetShell.svelte` |
| Kachel für App und Link | `AppTile` im Core (`core/designs/standard/AppTile.svelte`) |
| Raster, Ziehen, Tastatur | `frontend/components/DashboardGrid.svelte` |
| Befehlspalette, Einstellungen | `frontend/components/DashboardCommand.svelte`, `WidgetSettingsDialog.svelte` |
| Anordnung (rein, geprüft) | `frontend/lib/layout.ts` |
| Laden und Speichern | `frontend/lib/dashboardStore.svelte.ts` |
| Vorlagen | `backend/models.py`, `tables.py`, `templates.py`; `frontend/lib/templates.ts`, `components/TemplatesDialog.svelte` |
| Zustände der Widgets | `frontend/components/WidgetNotice.svelte` |
| Serverwerte | `extensions/system/backend/api.py` |
| Beispieldaten | `extensions/beispiele/frontend/sample.ts` |

Definition (Core, `widgets.ts`), Darstellung (Komponente), Daten (holt das Widget selbst) und
Anordnung (`layout.ts`) sind getrennt.

Was geplant ist: [Roadmap](roadmap/index.md).

## Vorlagen und Vorgabe je Gruppe

Seit [0.4](roadmap/v0-4/index.md). Die einzige Tabelle des Moduls, `dashboard_templates`
(`backend/models.py`): Name, Beschreibung, die Widgets einer Seite und `default_since`.

- **Teilen** geht nur über den Baustein des Core ([Teilen mit Gruppen](../../roadmap/v1-3-8/index.md#teilen-mit-gruppen)):
  `Table(sharable=True)`, `ShareDialog`, `/api/shares/dashboard_templates/<id>`. Wer eine Vorlage
  sieht, legt eine Kopie als neue Seite an; die Kopie gehört ihm.
- **Vorgabe je Gruppe:** wer das Recht `dashboard.vorgabe` hat (Einstellungen → Gruppen;
  Administratoren immer), macht eine Vorlage zur Startseite der Gruppen, für die sie geteilt ist.
  Ein Konto, das noch nichts angeordnet hat, sieht sie — ungespeichert, so folgt es einer
  geänderten Vorgabe, bis es selbst etwas ändert. **Seiten → Auf Vorgabe zurücksetzen** holt sie
  zurück. Gelten mehrere, gilt die neueste. `default_since` prüft der Server über `write_rights`,
  in `/api/db` wie beim Einspielen einer Sicherung.
- **Prüfung** wie die Anordnung (`state.check_template`, `pre_save`): Name, höchstens 60 Widgets,
  keine `javascript:`/`data:`-Adressen, 256 KB.
- In der **Sicherung** des Besitzers, in der **Suche** über alle Module (`/dashboard?vorlage=<id>`
  öffnet die Vorlagen), im **Leistungstest** (`dashboard.templates`) und in der **Demo** (Vorlagen
  „Vertrieb“ als Vorgabe und „Technik“).
- Vorlagen gehören einem Konto, nicht einem Unternehmen — wie die Anordnung selbst.

## Zustände der Widgets

Seit 0.4 zeigen die Widgets des Dashboards und seiner Erweiterungen Laden, Leer, fehlende
Einrichtung und Fehler gleich (`WidgetNotice`, für Erweiterungen über `public/index.ts`): Symbol,
ein Satz, die Meldung des Servers im Tooltip, wo es hilft ein Knopf (Deck: „Verbindungen“ für
Administratoren). Ein Widget lädt erst, wenn es in die Nähe des sichtbaren Bereichs kommt.

## Als YAML

Seit 26.10.2026 lässt sich das Dashboard unter „Bearbeiten“ → Seiten → YAML als Datei exportieren,
importieren (ersetzen oder anhängen, mit Vorschau und Bericht) und als Text bearbeiten; eine
`glance.yml` wird übernommen, soweit es passende Widgets gibt. Format und Grenzen:
[Dashboard 0.3](roadmap/v0-3/index.md#dashboard-als-yaml).

