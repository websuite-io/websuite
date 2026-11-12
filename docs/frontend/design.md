# Design und Einstellungen

## Design und Helligkeit

`app.css` benennt Farben semantisch (`--success-subtle-foreground`, nicht
`--green-100`), je einmal für hell und dunkel, und meldet sie über `@theme inline`
bei Tailwind 4 an. Dadurch zeigen alle Utility-Klassen auf `var(--…)` — und ein
Design lässt sich zur Laufzeit umstellen, ohne Neubau und ohne Neuladen. Ein Modul,
das nur Tokens benutzt, erbt Design, Helligkeit und Akzentfarbe ohne eine Zeile
Absprache.

Drei Ebenen, nicht zwei:

| Ebene | Wo | Wofür |
|---|---|---|
| Vorschau | `<style id="modulstack-design">` | was man **jetzt** sieht |
| Vorab-Kopie | `localStorage['design-theme']` | kein Aufblitzen beim Laden |
| Wahrheit | `user_settings.theme` | was **gilt** |

Die Regel, was ans Konto gehört und was aufs Gerät: ans Konto, wenn der Wert überall
dasselbe bedeutet (dunkel, orange); aufs Gerät, wenn er nur hier etwas benennt (die
Kennung eines Mikrofons).

## Design-Pakete

Seit [Core 1.3.12](../roadmap/v1-3-12/design-pakete.md). Die Gestaltung ist eine Erweiterung des Core: ein
**Design-Paket** mit `design.json`, `app.css`, den Bausteinen in `ui/` und `Hint`, `InfoHint`, `PillButton`,
`SelectionPill`, `AppTile`, `PageShell`. Mitgeliefert wird `core/designs/standard/`. Core und Module importieren
Gestaltung nur über `#design/…` (`#design/ui/button/index.ts`, `#design/PageShell.svelte`). Welches Paket gilt,
entscheidet beim Bauen `core/tools/design.mjs`.

**Ein eigenes Design** für ein Produkt, ohne den Core zu ändern:

1. In `products/<produkt>/product.json` `"design": "<name>"` eintragen.
2. `products/<produkt>/designs/<name>/design.json` anlegen: `{ "name": "<name>", "label": "…" }`, auf Wunsch
   `"extends": "<anderes Design>"` (ohne Angabe `standard`).
3. Nur liefern, was anders aussehen soll. Alles Fehlende kommt aus dem Design darunter.
   - **Tokens ändern:** eine kurze `app.css`, die die von `standard` relativ lädt
     (`@import '../../../../core/designs/standard/app.css';`) und danach Tokens in `:root` und `.dark` setzt.
   - **Einen Baustein ersetzen:** den ganzen Ordner `ui/<name>/` kopieren und ändern. Ersetzt wird immer ein
     ganzer Ordner, weil seine Dateien einander relativ laden.
   - Hilfsdateien unter `_intern/`. In CSS nie `#design/…`.

Was ein Design nicht ändern kann:
- die Namen der Tokens und die Akzente, denn Einstellungen → Darstellung schreibt sie;
- `ConfirmDialog`, den Toaster und die Teile zu Lizenz und Edition (Sperre, gesperrtes Modul, Abzeichen,
  Fußzeile, Einstellungen → Über). Diese zeichnet der Core mit eigenem Markup (`platform/license/protected.ts`).

Ein Design importiert nur aus sich selbst, über `#design/…`, aus npm und aus `utils.ts`, `color.ts`,
`layoutContext.ts` und `i18n.svelte.ts` des Core. Das prüft `check-layers.mjs`. Den Vertrag prüft
`core/frontend/design/designContract.test.ts` für jedes Design.

Die alten Pfade (`#core/design/ui/…`, `#core/shell/PageShell.svelte` …) leiten bis Core 1.3.13 noch um, für Module,
die nicht im Repository liegen.

## Meldungen

Seit [Core 1.0](../roadmap/v1-0/index.md). Vier Wege, je nach dem, was gemeldet wird:

| Was | Wie | Wo |
|---|---|---|
| etwas ausser Sicht ist fertig (Export, Import, Schalten) | Toast | `toast` aus `svelte-sonner`, `<Toaster />` in der Shell |
| ein Zustand an der Stelle selbst (Fehler beim Laden, Hinweis) | Alert in der Seite | `ui/alert` |
| ein Zustand der ganzen App (Verbindung, neue Fassung) | Alert, fest oben bzw. unten | `ConnectionBanner.svelte`, `UpdateNotice.svelte` |
| eine Seite wirft beim Zeichnen | Fehlerfeld statt der Seite, Kopfzeile bleibt | `ErrorPanel.svelte` (Fehlergrenze in der Shell, `src/routes/+error.svelte`) |

**`ui/alert`** hat fünf Varianten aus den Zustandsfarben: `default`, `destructive`, `warning`,
`success`, `info` — getönte Fläche (`--*-subtle`), passender Rand (`--*-border`), Schrift in der
dunklen Stufe (`--*-subtle-foreground`). Hell und Dunkel kommen aus den Tokens.

**Das Verbindungs-Banner** hört auf `apiFetch()` (`core/frontend/api/http.ts`), den einen Weg
zum Server, und auf `online`/`offline` des Browsers:

| Zustand | Farbe | Text |
|---|---|---|
| Verbindung weg (kein Netz, 502–504) | rot (`destructive`) | „Keine Verbindung zum Server“, mit „Erneut“ |
| wieder da | grün (`success`), 3 Sekunden | „Wieder verbunden“ |
| Neustart angekündigt (Installer) | blau (`info`) | „Server startet neu …“ |

Ist die Verbindung weg, fragt es `/api/health` (ohne Anmeldung) — erst alle 2, nach einer
halben Minute alle 5 Sekunden. Die Übergänge stehen rein und geprüft in
`shell/connectionState.ts`.

**Diagrammfarben** (`--chart-1` bis `--chart-5`, seit Core 1.0.1) sind abgeleitet: die
Akzentfarbe, dann `info`, `success`, `warning`, `award`. Ein Diagramm nennt sie in seiner
`ChartConfig` als `var(--chart-1)` usw. und geht so mit jedem Design mit.

**„Neue Fassung verfügbar“** erscheint, wenn `_app/version.json` eine andere Fassung meldet als
die geladene (SvelteKit fragt jede Minute) — etwa nach dem Installieren eines Moduls.

## Einstellungen: Entwurf gegen Gespeichert

Die Einstellungsseite hält zwei Kopien derselben Felder und vergleicht sie, statt
`changed`-Flags zu setzen — ein Flag bleibt stehen, wenn man einen Wert hin- und
zurückstellt, ein Vergleich nicht. Gespeichert wird über
[`/api/settings`](../../core/backend/platform/settings_api.py): Plattform- und Modulwerte in
**einem** Aufruf und einer Transaktion. Seit die Werte in getrennten Zeilen stehen,
wären es sonst zwei Anfragen — und scheitert die zweite, hätte man die Hälfte
gespeichert, ohne es zu merken.

### Die Reiter der Module

Die Seite kennt die Felder keines Moduls. Der Entwurf hat die Form
`{ platform, modules: { <id>: Werte } }`, und gerechnet wird mit einer Beschreibung, die
jedes Modul an seinem Registry-Eintrag anmeldet
([`moduleSettings.ts`](../../core/frontend/platform/moduleSettings.ts)):

| Teil | Wofür |
|---|---|
| `spec.defaults()` | Die Werte eines Kontos, das dieses Modul nie gespeichert hat |
| `spec.fromApi(values)` | Was der Server liefert, in gültige Werte — jedes Feld mit Rückfall |
| `spec.sections` | Abschnitt → Felder: was ein „Änderungen verwerfen" zurücknimmt |
| `component` | Zeichnet die Felder; bekommt `values`, `set`, `isDirty`, `discard` |

**Seit Core 0.8 stehen diese Einstellungen im Modul, nicht in den Einstellungen der
Plattform.** Das Modul legt eine eigene Route an (bei Skript `/scripts/einstellungen`, als
Unterpunkt in der Kopfzeile) und stellt
[`ModuleSettingsPage.svelte`](../../core/frontend/platform/ModuleSettingsPage.svelte) hinein:
sie lädt, hält den Entwurf dieses einen Moduls, zeigt „geändert“ je Abschnitt, fragt vor dem
Verlassen nach und speichert nur `{"modules": {"<id>": …}}`. Die Einstellungen der Plattform
behalten Darstellung, Geräte, Daten, Schnittstellen, Konto und Info.

Abschnitte eines Moduls tragen seine Kennung davor (`scripts.grading`), damit zwei Module
gleich benannte Abschnitte haben dürfen. Gespeichert werden nur die angemeldeten Module —
wer seine eigene Zeile schickt, kann die eines anderen nicht löschen.

Für „Skript üben" stehen Beschreibung und Reiter in
[`modules/scripts/frontend/lib/`](../../modules/scripts/frontend/lib/): Bewertung
(Punktabzüge) und Spracherkennung. Bis zum Umbau nach dem White Paper standen diese Felder
im Core.

Wie die Werte hinten liegen, steht unter
[Einstellungen und Sicherung](../backend/einstellungen-und-sicherung.md).

## Rahmen, Flächen, Design für alle

- **Ein Rahmen für alles:** Karten, Tabellen, Seitenleisten, Menüs, Auswahllisten, Popover und
  Dialoge zeichnen ihren Rand als `border` in `--border` — nicht als `ring`. Damit folgt jeder
  Rand der Farbe „Rahmen“ im Design. (Bis 19.10.2026 trugen Menüs und Dialoge aus shadcn
  `ring-1 ring-foreground/10` und sahen anders aus.)
- **Deckkraft der Flächen** (`--surface-opacity`, Regler im Design): wie viel Kartenfarbe bei
  „Flächen leicht durchsichtig“ bleibt; Vorgabe 72 %.
- **Design für alle:** Ein Admin speichert sein Design (Farben, Rahmen, Rundung, Deckkraft,
  freies CSS) mit „Als Vorgabe für alle“ (`/api/brand/theme`). Es steht als eigenes Stylesheet
  `#modulstack-team-design` **vor** dem des Kontos (`#modulstack-design`) — wer selbst etwas
  einstellt, behält seins. Es greift, sobald die Seite geladen hat (kein Bootstrap im ersten
  Zeichnen wie beim eigenen Design).

