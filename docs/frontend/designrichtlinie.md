# Designrichtlinie

**Verbindlich** für jede Oberfläche in Core und Modulen. Wer etwas baut oder ändert, hält
sich daran; was davon abweicht, wird beim Review zurückgegeben. Farben, Themes und Meldungen regelt [Design und Einstellungen](design.md).

Der Grundsatz: **ruhig, einheitlich, ohne Lesen bedienbar.** Jede Seite sieht aus, als käme
sie aus einer Hand. Was eine Komponente schon kann, wird nicht nachgebaut.

## Seitenrahmen

- Jede Seite steht in [`PageShell`](../../core/frontend/shell/PageShell.svelte). Der Rahmen
  liefert Rand, Breite und den Abstand oben und unten. Seiten setzen **kein eigenes `py-*`
  oder `pt-*`**.
- Eine App mit mehreren Seiten nutzt
  [`AppSidebarLayout`](../../core/frontend/shell/AppSidebarLayout.svelte): links Titel und
  [`SideList`](../../core/frontend/shell/SideList.svelte) mit Symbolen, rechts der Inhalt,
  am Handy eine Reihe zum Wischen. **Reiter in der Kopfzeile gibt es nicht.** Der Knopf neben
  dem Titel klappt die Leiste auf ihre Symbole ein — für alle Leisten zugleich; nichts davon
  baut eine App selbst. Die Leiste steht **am linken Rand des Bildschirms**, über die ganze
  Höhe unter der Kopfzeile und mit Rand zum Inhalt
  ([`EdgeSidebar`](../../core/frontend/shell/EdgeSidebar.svelte), auch für die Einstellungen).
- **Menü je Eintrag der Seitenleiste** (Core 1.3.8), wenn die Einträge Daten der Seite sind (Bereiche,
  Ordner, Listen) und nicht feste Seiten der App. Die Seite gibt sie nur an, gebaut wird nichts selbst:
  - `SideItem.menu` — eigene Einträge (`{ label, icon, onselect, disabled, destructive }`), Rotes
    steht zuletzt hinter einer Trennlinie;
  - `SideItem.onrename` — „Umbenennen“ direkt in der Zeile (Enter oder Verlassen übernimmt, Escape
    bricht ab, auch F2);
  - `SideGroup.onreorder(from, to)` — Sortieren durch Ziehen, mit der Tastatur über Alt + Pfeil
    hoch/runter und „Nach oben/unten“ im Menü; die neue Stelle wird angesagt (`aria-live`).

  Das ⋯ erscheint bei Hover und Fokus (am Touchgerät immer), Rechtsklick öffnet dasselbe Menü
  (Milchglas aus `ui/`). In der Reihe am Handy gibt es kein ⋯ — dort öffnet **langes Tippen** das Menü.
  Was das Menü kann, bleibt zusätzlich dort erreichbar, wo man den Eintrag bearbeitet (etwa das ⋯ am
  Kopf des Bereichs). Beispiel: Bereiche einer Bausteinart (`projekte.bausteine`, `TypePage.svelte`).
- **Eine Inhaltsbreite für alle Seiten der App:** höchstens 80 rem (1280 px), immer mittig —
  in der Fläche neben der Seitenleiste, sonst über die ganze Breite. Sie steht an einer Stelle
  (`page-shell` in `app.css`); Seiten setzen keine eigene Breite und kein `max-w-*` am Rahmen.
  Schmaler nur Anmeldung (`PageShell width="sm"`) und Einrichtung (`width="md"`).
- **Kopfzeile und Fenstertitel** im Ton von Karten und Seitenleiste (`bar-surface`): deckend,
  durchsichtig nur mit „Flächen leicht durchsichtig“.
- **Der Kopf einer Einstellungsseite** (Titel und „Speichern“) steht oben auf der Seite, ohne
  eigene Fläche, und klebt nicht.
- **Einstellungen:** sieben Bereiche — Darstellung (mit Geräten), Daten, Verbindungen (mit API
  und MCP), Konto, Module und Apps, Gruppen, Über (Info, Fehlermeldungen, Lizenzen). Was
  zusammengehört, steht als Abschnitte auf einer Seite; ein Abschnitt fasst lieber mehrere
  Zeilen zusammen (etwa „Ansicht“: Sprache, Helligkeit, Akzent), als für jede Wahl eine eigene
  Karte zu haben. Die Überschrift steht 8 px über ihrem Kasten (`SettingsSection`).

## Typografie

| Rolle | Klassen |
|---|---|
| Seitentitel (`h1`), einer je Seite | `text-2xl font-bold tracking-tight` |
| Abschnitt (`h2`) | `text-lg font-semibold tracking-tight` (wie `SettingsSection`) |
| Titel in einer Karte (`h3`) | `text-sm font-medium` |
| Fließtext | `text-sm` |
| Nebeninfo, Zähler | `text-xs text-muted-foreground` |
| Kennzahl (Widget, Seite) | Baustein [`ui/stat`](../../core/designs/standard/ui/stat/stat.svelte): `text-3xl font-semibold tracking-tight tabular-nums`, Veränderung als Chip |

Andere Größen gibt es nicht. Ausnahme: reine Handyansichten (etwa die Handy-Liste im CRM)
dürfen den Titel `text-xl` setzen.

## Flächen

| Fläche | Klassen |
|---|---|
| Karte | `rounded-lg border bg-card p-4 sm:p-5`; in Einstellungen immer [`SettingsSection`](../../core/frontend/platform/SettingsSection.svelte) |
| Kasten in einer Karte | `rounded-md border bg-muted/40 p-3` |
| Liste mit Trennlinien | `divide-y rounded-lg border bg-card` |
| Kachel einer App (Dashboard) | [`AppTile`](../../core/designs/standard/AppTile.svelte): wie eine Kurskarte - oben eine Bildfläche mit Rand in der Karte (Logo auf heller Fläche oder Symbol auf dunklem, leicht getöntem Titelbild), darunter zentriert und groß der Name |
| Leerer Zustand | `rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground` |

- **Kopfzeile:** Reiter und Fenster ohne Hinterlegung und ohne Rand — was vorn ist, steht hell (Schrift und Symbol), der Rest grau. Die eingeklappte Fensterliste erscheint am Rechner erst bei vielen Fenstern.
- **Umschalter** (Seiten des Dashboards, `ToggleGroup`, Auswahl wie Helligkeit oder Sprache, die Reihe der Seiten am Handy): die gewählte Möglichkeit hell in einer **gleitenden Pille mit Rand** (`#core/design/SelectionPill.svelte`), die übrigen nur grauer Text ohne Rand - nicht in der Akzentfarbe, kein Strich darunter. Die senkrechte Seitenleiste (`AppSidebarLayout` ab `lg`) bleibt, wie sie ist.
- **Menüs** (Popover, Dropdown, Kontextmenü, Auswahlliste) haben **Milchglas**: `bg-popover/75 backdrop-blur-xl` - das steckt in den Bausteinen unter `ui/`, nicht in jeder Verwendung. Dialoge bleiben deckend.
- **Dateien, Uploads, Aufgaben** als Liste: [`ui/attachment`](https://www.shadcn-svelte.com/docs/components/attachment) mit `state` (`idle`, `processing`, `error`, `done`).
- **Kennzahlen** mit [`ui/stat`](../../core/designs/standard/ui/stat/stat.svelte): Name klein, Zahl groß,
  Veränderung als Chip (grün heißt *besser*, auch wenn weniger besser ist: `better="down"`), Zeitraum
  darunter (`caption`), was verglichen wird im Tooltip (`deltaHint`). Gerechnet wird mit `change()`.
  Der Baustein ist keine Karte - er steht in einer Karte, einem Kasten oder einem Widget.
- **„Alle anzeigen →“** in der Kopfzeile eines Widgets: `href` in der Anmeldung des Widgets, der
  Rahmen zeigt den Link. Das Widget macht seinen Inhalt dann nicht selbst zum Link.
- **Keine Karte in einer Karte** (`Card.Root` in einem `SettingsSection`) — innen der Kasten.
- `rounded-xl` nur für die Handyliste von `SideList`; sonst `rounded-lg` (Karten) und
  `rounded-md` (Kästen, Knöpfe).
- Trennlinien (`Separator`, `border-t`) nur, wo zwei Teile derselben Karte getrennt werden
  müssen — nie zwischen Karten.

Rahmen immer als `border` (Farbe `--border`), auch an Menüs, Popover und Dialogen — nie
`ring` als Rand. Siehe [Design](design.md#rahmen-flächen-design-für-alle).

## Abstände

Eine Skala, keine Einzelwerte:

| Zwischen | Klasse |
|---|---|
| Abschnitten einer Seite | `space-y-8` |
| Teilen innerhalb einer Karte | `space-y-4` (gibt `SettingsSection` schon vor) |
| Label und Feld | `space-y-1.5` |
| Knöpfen in einer Reihe | `gap-2` |
| Einträgen einer Liste | `space-y-1` bis `space-y-2` |

- **Keine Abstand-Divs** (`<div class="h-8">`). Hat eine Komponente mehrere Abschnitte, gibt
  sie sich selbst eine Wurzel mit `space-y-8`.
- **Keine doppelten Abstände:** kein eigenes `mt-*`/`mb-*`, wenn das Elternelement schon
  `space-y-*` setzt; kein Wrapper mit eigenem `space-y-*` in einer Karte, die schon
  `space-y-4` hat.
- Keine leeren Spalten und keine festen Mindesthöhen, um etwas zu „füllen“.

## Text

- Eine Seite muss sich **ohne Lesen** bedienen lassen. Kein Absatz erklärt, was die
  Oberfläche schon zeigt.
- Erklärungen, die helfen, stehen **im Tooltip**: an der Überschrift
  (`SettingsSection description`) oder am Feld ([`InfoHint`](../../core/designs/standard/InfoHint.svelte)).
- Untertitel nur mit Inhalt (ein Zähler, ein Stand), nie als Satz über die Seite.
- Sichtbar bleiben nur Pflichthinweise (Lizenz), Warnungen und Fehler.
- Längere Nachschlagetexte (ein Dateiformat) eingeklappt (`<details>`).
- Jeder Text kommt über `t()`, auf Deutsch und Englisch ([Sprachen](sprachen.md)). Englische
  Texte sind kurz und duzen („you“), wie die deutschen.

## Bedienung

- **Ein** primärer Knopf je Ansicht (`Button` ohne `variant`); weitere `outline`.
- Knöpfe nur mit Symbol sind `ghost` und haben einen [`Hint`](../../core/designs/standard/Hint.svelte)
  (nicht `title=`).
- Status als farbiger Punkt, der Text im Tooltip; der Punkt trägt `role="img"` und `aria-label` ([Barrierefreiheit](barrierefreiheit.md)).
- Symbole aus `@lucide/svelte` (Typ `LucideIcon`), einfarbig, 14–16 px; in Seitenleisten über `SideList`.
  Marken-Logos hat Lucide 1.0 entfernt; wo eines nötig ist, liegt es als kleine Komponente im
  Modul (etwa `LinkedinIcon.svelte` im CRM).
- Links hinaus öffnen in einem neuen Tab und tragen ↗ (`ExternalLink`).

## Nummern

Nummern nach dem [ID-Schema](../module/crm/roadmap/v0-7/nummern.md) (`O20417P1202PR8T3`) stehen
**nie im Titel** und nie als erste, fette Spalte. Angezeigt werden sie mit Strichen zwischen den Gliedern
(`O20417-P1202-PR8-T3`), dezent, mit
[`RecordNumber`](../../core/frontend/design/RecordNumber.svelte):

- **Detailseite:** Titel nur der Name; die Nummer in der Zeile darunter, neben Stand und Organisation.
- **Liste:** eine kleine Spalte „Nr.“ hinter der Organisation (`whitespace-nowrap text-xs`), oder klein
  unter dem Namen.
- **Kopieren:** ein Klick auf die Nummer kopiert sie **ohne Striche** (wie gespeichert), mit Toast; das
  Kontextmenü bietet „Nummer kopieren“. Steht sie in einem Link oder einer Zeile, die selbst öffnet,
  `copy={false}` - dann bleibt nur das Kontextmenü.
- **Text ohne Komponente** (Auswahlliste, Toast, Dialogtitel): `formatNumber()` aus
  `#core/design/numbers.ts`; Meldungen der Glocke setzen die Striche selbst (`formatParams`).
- **Nicht** in Mails, PDFs, Exporten, Adressen und der API: dort die Form ohne Striche. Die Suche findet
  beide Formen (`core/backend/database/numbers.py`).

Die Regel kennt kein Modul, nur die Form: Glieder aus Buchstaben und Zahl, davor höchstens das
Kurzzeichen des Unternehmens (`OM-O2051-PR1-T1`). Ein Glied allein (`O20433`, `P1201`, `FZ3`) und
fremde Formen (`ACC-SINV-2026-0001`) bleiben, wie sie sind.

## Meldungen

- **Meldungen zu einer Aktion** — gespeichert, fehlgeschlagen, übernommen — erscheinen
  **unten rechts** als Toast (`toast.success` / `toast.error` aus `svelte-sonner`, Titel kurz,
  Einzelheiten in `description`). Kein roter Kasten oben in der Seite.
- **Farbig je Art:** Fehler rot, Erfolg grün, Warnung gelb, Hinweis blau, mit Fläche, Rand und
  Schrift aus den Tokens der Hinweiskästen (`--toast-*` in `app.css`, `richColors` in
  `ui/sonner`). Darum immer die passende Art wählen (`toast.error`, `.success`, `.warning`,
  `.info`); `toast()` ohne Art und `toast.loading` bleiben neutral. Ein Knopf in der Meldung
  („Erneut versuchen“) ist ruhig in ihrer Farbe getönt (Fläche, Rand, Schrift). Einen Schliessen-Knopf gibt es nicht.
- Unten rechts stehen auch die Meldungen der Hülle: Verbindung (`ConnectionBanner`) und neue
  Fassung (`UpdateNotice`).
- **An Ort und Stelle** bleiben nur: Fehler an einem Feld (`FieldError`), Fehler in einem
  offenen Dialog, ein Ladefehler, der den Inhalt ersetzt, und Zustände, die bleiben (etwa
  „letzte Aktion abgebrochen“ an einer App).

## Footer

Auf jeder Seite unten der Lizenzhinweis, nur Text, `text-xs text-muted-foreground/70`
(`Shell.svelte`), als Link auf Einstellungen → Über, daneben „Quellcode auf GitHub“
(`core/frontend/platform/license/source.ts`). Er gehört zu den geschützten Angaben (`licenses/ADDITIONAL-TERMS.md`) und bleibt stehen;
in einem Fenster (eingebettet) nicht doppelt.

## Marke

Der Name der App steht nie fest im Code: `{BRAND.name}` im Markup, `{brand}` in Texten; Logo
und Symbol aus `BRAND`. „modulstack.app“ nur, wo der Core gemeint ist (Info: „Core“). Siehe
[Marke](marke.md).

## Farben

Nur Tokens (`bg-card`, `text-muted-foreground`, `bg-success-subtle` …), nie feste Farbwerte
oder Tailwind-Paletten (`bg-gray-100`). Begründung und Liste: [Design und Einstellungen](design.md).

- **Grau ist kühl, aber kaum gesättigt** (Farbton 264; im Dunklen wenig Sättigung wie Tailwinds „Zinc“, mehr wirkte blau): sehr helles Grau als
  Seitenhintergrund, weisse Karten, feine graue Ränder. Der warme Ton aus „Stone“ wirkte
  orangestichig (geändert am 20.10.2026).
- **Blau ist die Standard-Akzentfarbe** (seit 20.10.2026, vorher Orange); die anderen stehen unter
  Einstellungen → Darstellung. Der aktive Eintrag in Seitenleiste und Reitern ist hellblau
  hinterlegt, mit blauem Rand und blauer Schrift (`bg-primary/10`, `border-primary/30`,
  `text-primary`) — er folgt also jeder Akzentfarbe.
- **Hintergrundbild im hellen Modus:** scharf, ohne Weichzeichnung; der Schleier richtet sich
  nach dem Bild (`BackgroundImage`, `imageBrightness.ts`): 62 % bei einem dunklen Foto, 40 % bei
  einem hellen. Am schönsten ist
  ein eigenes helles Bild für den hellen Modus (Einstellungen → Darstellung).

## Bewegung

Die App soll sich weich anfühlen, ohne dass man auf etwas wartet.

- **Kurz:** 150–200 ms, `ease-out`. Nichts, was länger als eine Viertelsekunde dauert.
- **Nur Deckkraft, Lage und Grösse**, nie Farbe als einzige Rückmeldung.
- **Wo:** Seiten blenden beim Öffnen ein (`animate-page-in`, steckt in `PageShell`); Dialoge,
  Sheets, Menüs, Popover und Tooltips gleiten auf und zu (`tw-animate-css`, steckt in `ui/`);
  Seitenleisten klappen mit animierter Spalte ein; Fenster im Desktop öffnen mit kurzem Zoom und
  gleiten beim Andocken, Maximieren und Wiederherstellen — aber **nicht**, während man sie
  zieht; Listen dimmen beim Nachladen statt zu springen.
- **Nichts springt:** was ausblendet, behält seinen Platz, bis die Bewegung fertig ist — sonst
  rutscht der Rest (so bleiben die Symbole der eingeklappten Seitenleiste stehen).
- **„Bewegung reduzieren“** im Betriebssystem schaltet alles ab (`app.css`, `@layer base`).
  Neue Bewegung kommt über Klassen, nicht über JavaScript-Zeitgeber.
- **Vorsicht mit `duration-*` ohne `transition-*`:** es setzt die Dauer *jedes* Übergangs
  (`transition-property` ist von Haus aus `all`) — ein Element, das dem Zeiger folgen soll,
  zieht dann hinterher. Für Einblendungen `animate-pop-in` bzw. `animate-page-in` nehmen.

## Handy

- Die Seitenleiste wird zur Reihe zum Wischen (macht `AppSidebarLayout`).
- Tippflächen mindestens 44 px (`pointer-coarse:h-11` o. ä.).
- Nichts darf seitlich überstehen; breite Tabellen scrollen in ihrem Kasten.

## Prüfen vor dem Commit

Bildschirmfoto der geänderten Seiten in **hell und dunkel**, bei **390 px** und
**1280 px** Breite. Dabei auf große leere Flächen, doppelte Abstände und sichtbare
Erklärtexte achten.
