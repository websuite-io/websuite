# Barrierefreiheit

Jede Oberfläche soll mit Tastatur und Bildschirmleser bedienbar sein und genug Kontrast haben
(WCAG 2.1 AA). Geprüft wird das mit [axe-core](https://github.com/dequelabs/axe-core) gegen einen
laufenden Server. Plan und Stand: [Core 1.3.8](../roadmap/v1-3-8/index.md#barrierefreiheit-prüfen).

## Prüfen

```bash
A11Y_USER=… A11Y_PASSWORD=… npm run a11y -- http://localhost:5173
npm run a11y -- http://localhost:5173 --nur crm --themen hell --breiten 1280 --alle
```

`core/tools/a11y.mjs` meldet sich an, ruft jede Seite in hell und dunkel bei 390 und 1280 px auf
(Playwright, Chromium) und lässt axe darüber laufen. Ausgegeben werden die Regeln nach Schwere
(critical, serious, moderate, minor), je Regel die Seiten und die ersten Stellen; `--json` gibt alles
aus, `--alle` zeigt auch die leichten Regeln. Bei schweren Funden (critical, serious) endet der Lauf
mit Fehlercode 1. axe-core und playwright-core sind fest gepinnte `devDependencies` — nichts davon
kommt ins Produkt.

**Welche Seiten:** die des Core in `core/tools/a11y-pages.json`, dazu je eingeschaltetem Modul
`a11y_pages` in seiner `module.json` — ein Pfad oder `{ "path", "name", "click" }`. `click` öffnet
vorher etwas (einen Dialog); `{tabelle}` im Pfad wird die Kennung der ersten Zeile dieser Tabelle
(`/crm/organisation/{crm_organizations}`). Fehlt die Zeile, wird die Seite übersprungen. Ein Konto mit
Adminrecht sieht alle Seiten.

Was axe nicht sieht, bleibt Handarbeit: die Reihenfolge beim Tabben, ob der Fokus nach einem Dialog
zurückkommt, ob eine Meldung vorgelesen wird.

## Regeln für neue Bausteine

- **Ein Name für jedes Bedienelement.** Knöpfe nur mit Symbol bekommen `aria-label` (der `Hint`
  zeigt denselben Text). Felder hängen über `Label for` am Feld; steht ein Radio- oder
  Kontrollkästchen in einem `FieldLabel`, zeigt `aria-labelledby` auf seinen Text. Schieberegler
  (`label` an `Slider`), Fortschritt (`aria-label` an `Progress`) und versteckte Datei-Felder
  brauchen ihn ebenso.
- **Der sichtbare Text ist Teil des Namens.** Kein `aria-label`, das den sichtbaren Text ersetzt;
  mehr Zusammenhang kommt als `<span class="sr-only">` dazu. Ist der Text am Handy ausgeblendet,
  `sr-only sm:not-sr-only` statt `hidden sm:inline` und `aria-label`.
- **`aria-label` nur mit Rolle.** Auf `span` und `div` ohne Rolle verbietet ARIA es. Status-Punkte und
  Symbole mit Bedeutung tragen `role="img"`; nur Schmuck ist `aria-hidden="true"`.
- **Kontrast über Tokens.** `--muted-foreground` ist die hellste Schrift; keine Deckkraft auf
  Schrift (`text-muted-foreground/50`, `/70`). Ein abgeschalteter Bereich, der blass sein soll, trägt
  `aria-disabled` (dann gilt die Kontrastregel nicht). Die Marke dunkelt `brand.mjs` (`readableBrand`)
  und das Portal `portalColors` (`readableOnWhite`) ab, bis Weiß darauf 4,5 : 1 erreicht.
- **Auch beim Darüberfahren.** Kein Hover mit Deckkraft auf einer gefüllten Fläche (`hover:bg-primary/80`
  hellt den Knopf auf); der primäre Knopf nimmt `hover:bg-primary-hover` (Core 1.3.8). Der Browser-Test
  `core/designs/standard/knopf-kontrast.browser.mjs` prüft jede Variante von `ui/button` hell und dunkel
  für jeden Akzent.
- **Aufbau.** Die Hülle (`Shell.svelte`) stellt `<main>`; Seiten bringen kein eigenes. Die
  Seitenleiste einer App (`AppSidebarLayout`) ist eine `nav` mit dem Namen der App, die Gruppen
  darin sind benannte `group`. Jede weitere `nav` braucht einen eigenen Namen. `dl` enthält nur
  `dt`/`dd` (oder `div` um ein Paar); eine Liste von Angaben ohne Begriffe ist ein `div`.
- **Scrollen mit der Tastatur.** `ScrollArea` ist fokussierbar; eine eigene scrollende Fläche
  braucht `tabindex="0"`.
- **Überschriften ohne Sprung.** Unter dem `h1` der Seite kommt `h2` (Abschnitt), dann `h3`
  (Karte) — nicht gleich `h3`. Stehen Karten ohne Abschnitt direkt unter dem `h1` (Detailseiten,
  Widgets im Dashboard), ist ihr Titel ein `h2` — mit derselben Klasse wie sonst (`text-sm
  font-medium`), die Ebene ändert am Aussehen nichts.

## Stand

Lauf vom 29.10.2026 gegen die Entwicklungsdaten, zuletzt 32 Seiten des Core und der Module, je hell
und dunkel bei 390 und 1280 px (128 Prüfungen) — keine Funde, auch keine leichten:

| | critical | serious | moderate |
|---|---|---|---|
| erster Lauf (28.10.2026) | — | 965 schwere zusammen | — |
| nach Tokens, Marke, Namen (Vormittag 29.10.) | 12 | 144 | 2 992 |
| nach `role="img"`, `<main>`, Navigation, Kontrast (29.10.) | 0 | 4 | 14 |
| nach `dl` an der Ticketseite und Kartentiteln als `h2` (29.10.) | 0 | 0 | 0 |

Die großen Brocken waren Status-Punkte mit `aria-label` ohne Rolle (108 Stellen in vielen Modulen,
an der Quelle mit `role="img"` behoben), fehlendes `<main>` (2 806 Stellen `region` und 120
`landmark-one-main`, behoben in der Hülle), gleich benannte Navigationen der Seitenleiste und die
Motoren in den Skript-Einstellungen ohne Namen (12, kritisch).

### Rest

| Regel | Wo | Was zu tun ist |
|---|---|---|
| übersprungen | `/scripts/{scripts}`, `…/edit` | das Prüfkonto hat kein Skript; mit Demo-Daten erneut prüfen |
| Handarbeit | alle | Tastatur, Fokus nach Dialogen, Vorlesen von Meldungen |

Behoben am 29.10.2026: `definition-list` (serious, 4) an der Ticketseite — „Angelegt/Geändert“ ist ein
`div` wie am Projekt; `heading-order` (moderate, 12) — die Kartentitel der Widgets (`WidgetShell`) und
der Detailseiten von Organisation und Kontakt im CRM sind `h2`. Bildschirmfotos hell/dunkel bei 390
und 1280 px vorher und nachher ohne sichtbaren Unterschied.
