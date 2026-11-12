# Design-Pakete

**Status:** ✅ Stufe 1 gebaut (11.11.2026), Stufe 2 und 3 geplant · Plan Fassung 2 nach der Prüfung mit dem Elephant-Goldfish Model · **Gehört zu:**
[Core 1.3.12](index.md) · **Auslöser:** eine neue App auf modulstack.app mit eigenem Aussehen, ohne den Core zu
ändern · **Entschieden am 11.11.2026:** das Design wird eine Erweiterung des Core, die das Produkt wählt.

Heute steckt die Gestaltung mitten im Core: Tokens und Komponentenstil in `core/frontend/design/app.css`, 37
UI-Bausteine in `core/frontend/design/ui/`, dazu `Hint`, `InfoHint`, `PillButton`, `SelectionPill`, `AppTile` und
der Seitenrahmen `PageShell`. Rund 470 Dateien (361 in `modules/`, 112 im Core) importieren sie über feste Pfade.
Wer ein anderes Aussehen will, muss den Core ändern.

## Ziel und Nicht-Ziele

**Ziel:** Ein Produkt nennt in `product.json` sein Design (`"design": "<name>"`). Ein neues Design liegt in
`products/<produkt>/designs/<name>/`, nennt in `design.json` das Design, auf dem es aufbaut, und ersetzt nur die
Bausteine, die anders aussehen sollen. Alles andere kommt aus dem Design darunter. Am Core ändert sich dafür keine
Zeile.

**Nicht-Ziele in Stufe 1:**

- kein Umschalten zur Laufzeit – das Design wird beim Bauen gewählt, wie Marke und Module; Farben, Rundung und
  freies CSS stellt man wie bisher unter Einstellungen → Darstellung um;
- Kopfzeile, Seitenleiste (`AppSidebarLayout`, `EdgeSidebar`) und `Shell.svelte` bleiben im Core (Stufe 2);
- die festen Tailwind-Klassen in den Modulen (86 Dateien mit `rounded-lg border bg-card`, 74 mit
  `text-2xl font-bold tracking-tight`) bleiben (Stufe 3). Bis dahin ändert ein neues Design vor allem Tokens und
  Bausteine;
- keine Prüfung der Props eines ersetzten Bausteins gegen seine Aufrufer – `svelte-check` prüft gegen `standard`
  (Stufe 2, ein Lauf je Design);
- die erste Farbe vor dem Laden (`src/app.html`) und das Manifest bleiben die von `standard`; ein Design, das
  `--background` stark ändert, blitzt beim Laden kurz (Stufe 2).

## Begriffe

| Begriff | Bedeutung |
|---|---|
| **Design-Paket** | ein Ordner mit `design.json` und Bausteinen des Vertrags (oder einem Teil davon) |
| **Baustein** | ein Ordner `ui/<name>/` als Ganzes, oder eine Datei im Wurzelordner (`app.css`, `Hint.svelte` …) |
| **Vertrag** | die Bausteine von `core/designs/standard/`; Tests (`*.test.ts`, `*.browser.mjs`) und `design.json` zählen nicht dazu |
| **Kette** | das gewählte Design, sein `extends`, dessen `extends` … bis `standard` |
| **`#design/…`** | der eine Weg, auf dem Core und Module Gestaltung importieren |

## Entschieden

1. **Eigene Art von Core-Erweiterung, nicht `core/extensions/`.** Die Erweiterungen dort schaltet man im Betrieb
   ein und aus („aus heißt aus“). Ein Design kann nicht aus sein – es gibt immer genau eines, und es wird beim
   Bauen gewählt. Darum `core/designs/<name>/` mit `design.json`.
2. **Gestaltung und Logik trennen** – vollständige Zuordnung unter [Dateien](#dateien). Ins Design-Paket kommt, was
   nur aussieht; was etwas entscheidet, sperrt oder geprüft sein muss, bleibt im Core.
3. **Ersetzt wird ein ganzer Baustein.** Ein Ordner `ui/<name>/` kommt ganz oder gar nicht aus einem Design –
   seine Dateien laden einander relativ (`./button.svelte`), und eine einzeln ersetzte Datei würde still nicht
   wirken. Zwischen Bausteinen wird über `#design/…` importiert (der Dialog holt den Knopf über
   `#design/ui/button/index.ts`, `InfoHint` den `Hint` über `#design/Hint.svelte`), damit eine Ersetzung überall
   wirkt.
4. **`app.css` erbt per relativem `@import`.** Wer nur Tokens ändert, schreibt eine kurze `app.css`, die die von
   `standard` mit relativem Pfad lädt und danach Tokens überschreibt. `#design/…` in CSS (`@import`, `<style>`) ist
   verboten – Vites CSS-Auflösung kennt das Plugin nicht und fiele still auf `standard` zurück.
5. **Die Namen der Tokens und die Akzente sind Teil des Core.** Einstellungen → Darstellung, „Design für alle“
   und die Akzente schreiben `--primary`, `--card`, `--radius` … (`designTokens.ts`) und setzen `data-accent`
   (`accent.ts`). Ein Design muss die Tokens in hell und dunkel und die Akzentblöcke bedienen; der Vertragstest
   prüft es an der `app.css`, die am Ende gilt.
6. **Logik bleibt im Core, auch wenn sie in einem Baustein lag:**
   - `ConfirmDialog` (Versprechen auflösen, Escape heißt Nein, Fokus auf „Abbrechen“ bei Gefährlichem) zieht aus
     `ui/dialog/` nach `core/frontend/shell/ConfirmDialog.svelte` und benutzt nur die Bausteine `ui/dialog` und
     `ui/button`;
   - der Toaster (`ui/sonner`) wird nicht Teil des Vertrags (`core/frontend/design/sonner/`), weil Meldungen wie
     der Hinweis zur Edition über ihn laufen;
   - `IN_APP_LAYOUT` (Kontext zwischen `AppSidebarLayout` und `PageShell`) zieht nach
     `core/frontend/design/layoutContext.ts`.
7. **Übergang:** Die alten Pfade (`#core/design/ui/…`, `#core/design/Hint.svelte` …, `#core/shell/PageShell.svelte`)
   bleiben eine Version lang gültig: `package.json` leitet sie auf `standard` um, das Plugin löst sie wie
   `#design/…` entlang der Kette auf. So brechen weder Module, die Kunden selbst installiert haben, noch Dateien,
   an denen gerade jemand arbeitet. Im Repository schreibt ein Skript alle Importe um; `check-layers.mjs` meldet
   alte Pfade. Entfernt werden die Umleitungen in 1.3.13.
8. **Ungenutztes vor dem Umzug löschen:** `ui/sidebar` wird nirgends benutzt und kommt nicht in den Vertrag.

## design.mjs

`core/tools/design.mjs`, eingebunden in `vite.config.ts` und `vitest.config.ts`:

- `designChain(root, product) → string[]` – die Ordner der Kette, das gewählte Design zuerst. Das Produkt kommt
  aus `productFolder()` (`brand.mjs`, `MODULSTACK_PRODUCT`). `"design"` fehlt → `["core/designs/standard"]`.
  Gesucht wird ein Name erst in `products/<produkt>/designs/<name>/`, dann in `core/designs/<name>/`;
  `extends` folgt derselben Suche, fehlt es, gilt `standard`.
- `design.json`: `{ "name", "label", "extends"? }`, `name` gleich dem Ordnernamen.
- Unbekanntes Design, Kreis, kaputte `design.json` → Fehler beim Start mit klarem Text (wie `brand.mjs`), nie ein
  stiller Rückfall.
- `resolveDesignFile(chain, subpath) → string | null` – der Baustein entscheidet: bei `ui/<name>/…` das erste
  Glied, das den Ordner `ui/<name>/` hat; sonst das erste, das die Datei hat.
- `designPlugin({ design? }) → Plugin`, `name: 'modulstack-design'`, `enforce: 'pre'`, damit es vor der Auflösung
  über `package.json` greift. Anhänge (`?inline`, `?url`) bleiben erhalten. `vitest.config.ts` zwingt
  `design: 'standard'` – die Tests des Core prüfen den Core, die Designs prüft der Vertragstest.
- Im Entwickeln startet der Server neu, wenn sich `design.json` oder `product.json` ändert.

## Lizenz und Edition

Der Schutz liegt bei der Lizenz und am Server: die Signatur des Schlüssels (`edition.py`), die Tür für Module
(`module_gate.py`). Kein Design ändert daran etwas. In der Oberfläche schützt Stufe 1 **gegen Versehen, nicht
gegen Absicht** – wer den Code ändert, kann alles ändern; dagegen hilft nur die Lizenz.

Diese Teile darf kein Design weglassen oder umschreiben, darum bauen sie **auf keinem Baustein des Vertrags** auf,
sondern auf eigenem Markup im Core mit Klassen aus Tokens:

| Teil | Datei |
|---|---|
| Sperre „Lizenz einrichten“ | `core/frontend/shell/SetupPendingPanel.svelte` (Zustand aus `core/frontend/platform/license/licenseGate.svelte.ts`) |
| Gesperrtes Modul | `core/frontend/shell/ModuleOffPanel.svelte` |
| Hinweis zur Edition | `core/frontend/shell/EditionNotice.svelte` über den Toaster des Core |
| Abzeichen der Edition, Fußzeile mit Lizenz und Quelltext (`core/frontend/platform/license/source.ts`) | `core/frontend/shell/Shell.svelte` |
| Einstellungen → Über: Lizenz | `core/frontend/platform/license/LicenseSettings.svelte`, `LicenseSummary.svelte` |

`check-layers.mjs` prüft, dass diese Dateien nichts aus `#design/…` laden; im Abzeichen und in der Fußzeile von
`Shell.svelte` steht kein Baustein. Verstecken per CSS kann ein Design trotzdem, wie das freie CSS eines
Administrators – das fängt erst der Browser-Test aus Stufe 2.

## Regeln für Design-Pakete

`check-layers.mjs` kennt die Art `design` (`core/designs/*`, `products/*/designs/*`):

- ein Design importiert aus sich selbst, über `#design/…`, aus npm und aus genau diesen Dateien des Core:
  `#core/design/utils.ts`, `#core/design/is-mobile.svelte.ts`, `#core/design/color.ts`, `#core/design/theme.ts`,
  `#core/design/layoutContext.ts`, `#core/i18n/i18n.svelte.ts`. Nicht aus `$app/…`, `#modules/…` oder anderen
  Teilen des Core. Das hält den Code sauber; eine Sandbox ist es nicht.
- niemand importiert ein Design über seinen Pfad (`core/designs/…`, `products/*/designs/…`).
- Core und Module laden über `#design/…` beim Bauen Code aus dem Produkt – dieselbe ausdrückliche Ausnahme wie
  `virtual:brand`.

`check-security.mjs` prüft auch `products/*/designs/` (kein `{@html}`, kein `innerHTML`).

## Vertrag und Prüfung

`core/frontend/design/designContract.test.ts` geht ohne Plugin über das Dateisystem und jedes Design
(`core/designs/*`, `products/*/designs/*`):

- `design.json` ist gültig, die Kette endet bei `standard` ohne Kreis;
- jeder Baustein des Designs ist auch einer in `standard`; ein ersetzter Ordner hat alle Dateien, die der in
  `standard` hat; Hilfsdateien nur unter `_intern/`;
- eine ersetzte `index.ts` exportiert dieselben Namen wie die von `standard`;
- die geltende `app.css` (samt relativ geladener Dateien) setzt jedes Token aus `designTokens.ts` in `:root` und
  `.dark` und hat die Akzentblöcke; kein `#design/` in CSS.

## Dateien

| Datei | Art | Was |
|---|---|---|
| `core/designs/standard/design.json` | neu | `{ "name": "standard", "label": "Standard" }` |
| `core/designs/standard/app.css`, `appCss.test.ts` | verschoben | aus `core/frontend/design/`; Pfad zu `accent.ts` im Test angepasst |
| `core/designs/standard/ui/` | verschoben | alle Bausteine außer `sonner`, `sidebar` und `dialog/confirm-dialog.svelte` |
| `core/designs/standard/Hint.svelte`, `InfoHint.svelte`, `PillButton.svelte`, `SelectionPill.svelte`, `AppTile.svelte` | verschoben | aus `core/frontend/design/` |
| `core/designs/standard/PageShell.svelte` | verschoben | aus `core/frontend/shell/` |
| `core/designs/standard/knopf-kontrast.browser.mjs` | verschoben | Adresse des Knopfs angepasst |
| `core/frontend/design/ui/sidebar/` | gelöscht | ungenutzt |
| `core/frontend/design/sonner/` | verschoben | aus `ui/sonner/`, bleibt Core |
| `core/frontend/shell/ConfirmDialog.svelte` | verschoben | aus `ui/dialog/confirm-dialog.svelte` |
| `core/frontend/design/layoutContext.ts` | neu | `IN_APP_LAYOUT` |
| bleibt in `core/frontend/design/` | – | `utils.ts`, `is-mobile.svelte.ts`, `color.ts`, `theme.ts`, `accent.ts`, `designTokens.ts`, `designTheme.svelte.ts`, `DesignSettings.svelte`, `CssEditor.svelte`, `monaco.ts`, `safeHref.ts`, `numbers.ts`, `reorder.ts`, `RecordNumber.svelte`, `ChangeHistory.svelte`, `FileAttachments.svelte`, `FilePicker.svelte`, `brand/`, `data-table/`, `custom-fields/`, `import/` und ihre Tests |
| `core/tools/design.mjs`, `design.test.ts` | neu | Kette, Auflösen, Plugin |
| `core/frontend/design/designContract.test.ts` | neu | Vertrag |
| `package.json` | ändern | `#design/*` und die Umleitungen in `imports` |
| `vite.config.ts`, `vitest.config.ts` | ändern | `designPlugin()` |
| `products/websuite/product.json` | ändern | `"design": "standard"` |
| `core/tools/check-layers.mjs`, `check-security.mjs` | ändern | Regeln oben |
| `core/tools/browser-test.mjs` | ändern | sucht auch unter `core/designs/` |
| `core/tools/palette-audit.mjs` | ändern | ausgenommen `core/designs/` statt `core/frontend/design/ui/` |
| `core/tools/brand.mjs` | ändern | der Watcher übergeht `designs/` |
| `core/tools/scaffold.mjs`, `components.json`, `dev.sh`, `COPYRIGHT.md` | ändern | neue Pfade |
| `SetupPendingPanel`, `ModuleOffPanel`, `Shell.svelte` (Abzeichen), `LicenseSettings` | ändern | ohne Bausteine |
| alle Importe in `core/`, `modules/`, `src/` | ändern | per Skript auf `#design/…`, danach `grep` ohne Treffer |
| `docs/frontend/design.md`, `docs/ordnerstruktur.md`, Pfade in der übrigen Doku | ändern | Abschnitt „Design-Pakete“ |

## Schritte

1. `design.mjs` mit Test, `#design/*` und Umleitungen in `package.json`, Plugin in Vite und vitest.
   Probe: ein Design mit eigener `app.css` und eigenem Knopf (nur lokal) baut, und der Build enthält beides.
2. `ui/sidebar` löschen, `ConfirmDialog`, `sonner`, `IN_APP_LAYOUT` umziehen, Bausteine mit `git mv` verschieben,
   Importe per Skript umschreiben. Danach `npm run check` und `npm test`.
3. Lizenzteile ohne Bausteine, Regeln in `check-layers.mjs` und `check-security.mjs`, Vertragstest.
4. `npm run check`, `npm test`, `pytest`, `npm run build`; Bildschirmfoto hell/dunkel bei 390 und 1280 px von
   Dashboard, Darstellung und einer Modulseite mit Dialog – nichts darf anders aussehen.
5. Doku.

## Risiken

| Risiko | Gegenmittel |
|---|---|
| Ein Import bleibt auf dem alten Pfad | die Umleitung hält ihn lauffähig; `check-layers.mjs` meldet ihn |
| Tailwind findet die Klassen im verschobenen Ordner nicht | Tailwind 4 sucht ab dem Arbeitsordner; Build und Bildschirmfoto prüfen es |
| Tailwind nimmt Klassen nicht gewählter Designs mit | hingenommen – wenige Bytes CSS |
| Andere Sitzungen ändern gleichzeitig dieselben Dateien | ihre Dateien behalten dank Umleitung den alten Pfad oder bekommen nur die Importzeilen; gestaged wird nur der eigene Anteil |
| Ein Design verändert Bedienbarkeit (Fokus in `Hint`, Tastatur in `AppTile`) | ein Design trägt dafür Verantwortung; die Browser-Tests laufen auch für Designs (Stufe 2) |

## Erledigt

Erledigt (11.11.2026), Stufe 1: `core/tools/design.mjs` mit `design.test.ts`, `core/designs/standard/`, alle Importe
auf `#design/…` (489 Dateien), Umleitungen der alten Pfade, `ConfirmDialog`, Toaster und `IN_APP_LAYOUT` im Core,
Lizenzteile mit `platform/license/protected.ts`, Regeln in `check-layers.mjs`, `check-security.mjs` und
`check-i18n.mjs`, `designContract.test.ts`. Geprüft: `npm run check`, `npm test`, `pytest`, Build. Das CSS von
`standard` hat dieselben Klassen wie vorher, bis auf die der gelöschten `ui/sidebar`. Ein Probe-Design (kurze
`app.css` mit relativem `@import` und eigenem `ui/button`, nur lokal) wurde gebaut und gewann. Mit einem kaputten
Probe-Design scheitern alle fünf Vertragsprüfungen.

Abweichungen vom Plan:

- `is-mobile.svelte.ts` brauchte nur die ungenutzte `ui/sidebar` und ist mit ihr gelöscht. Damit stehen
  `is-mobile.svelte.ts` und `theme.ts` nicht mehr in der Liste, die ein Design vom Core benutzen darf.
- Der Dialog mit dem Lizenztext (`LicenseDialog.svelte`) zeichnet weiter mit `ui/dialog`. Die Links zu Lizenz und
  Quelltext stehen geschützt in Einstellungen → Über und in der Fußzeile. Den Dialog ohne Baustein zu bauen,
  kommt in Stufe 2.
- Die Formen (`--spacing`, Schriftgröße, Deckkraft) prüft der Vertrag nicht. `--spacing` bringt Tailwind mit, die
  übrigen haben ihren Rückfall in `designTokens.ts`.

## Stufe 2 und 3

- **Stufe 2 – Rahmen als Gestaltung:** Kopfzeile, Seitenleiste und `AppSidebarLayout` in Gestaltung (Design) und
  Verhalten (Core) trennen; Browser-Test, dass Lizenz und Quelltext sichtbar verlinkt sind; `svelte-check` je
  Design gegen die Aufrufer; erste Farbe und Manifest aus dem Design.
- **Stufe 3 – Bausteine statt Klassen:** `PageTitle`, `Section`, `Card` im Vertrag; die Module stellen um
  (rund 160 Dateien), danach meldet `check-layers.mjs` die festen Klassen.
- **1.3.13:** die Umleitungen der alten Pfade entfernen.
