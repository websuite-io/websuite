# Marke

Was die App „ist“ — Name, Logo, Symbole, App-Manifest —, steht **nicht im Core, sondern im
Produkt**. So entstehen die offene Ausgabe und der Marken-Build aus demselben Code
([Open Source und Marke](../roadmap/v1-3/repositories.md#open-source-und-marke)). Der Core heißt
immer **modulstack.app** — [Namen](../namen.md). Die Marke von WebSuite (Dateien, Farbe, Fuß der
Seite): [Marke WebSuite](../websuite/marke.md).

## Woher

`products/<produkt>/product.json`, Abschnitt `brand`, die Dateien daneben:

```json
"brand": {
  "name": "Meine App",
  "description": "Meine App – was sie tut, in einem Satz.",
  "icon": "brand/icon.png",
  "icon_dark": "brand/icon-dark.png",
  "logo_light": "brand/logo-light.png",
  "logo_dark": "brand/logo-dark.png",
  "favicon": "brand/favicon.png",
  "apple_touch_icon": "brand/apple-touch-icon.png",
  "icon_192": "brand/icon-192.png",
  "icon_512": "brand/icon-512.png"
}
```

Fehlt `brand` oder ein Feld, gilt die neutrale Vorgabe aus
`core/frontend/design/brand/default/` (modulstack.app). Eine genannte, aber fehlende Datei bricht
den Start ab — lieber laut als ein falsches Logo.

## Wie

`core/tools/brand.mjs` (in `vite.config.ts` und `vitest.config.ts`) liest das Produkt
(`MODULSTACK_PRODUCT`, wie der Server) und macht daraus:

| Was | Wo |
|---|---|
| `BRAND.name`, `BRAND.icon`, `BRAND.iconDark`, `BRAND.logoLight`, `BRAND.logoDark` | `core/frontend/design/brand/brand.ts` (Modul `virtual:brand`) |
| `BRAND.legal` — welche Rechtstexte das Produkt unter `legal` nennt (`terms`, `trademarks`, `commercial`); die Lizenzseite zeigt nur diese, den Punkt zur Marke nur mit `trademarks` | `core/frontend/platform/license/summary.ts` |
| `{brand}` in jedem Text | `t()` setzt es selbst ein (`core/frontend/i18n/i18n.svelte.ts`) |
| Titel vor dem ersten Zeichnen, Name auf dem Startbildschirm | `%sveltekit.env.PUBLIC_BRAND_NAME%` in `src/app.html` |
| `/favicon.png`, `/apple-touch-icon.png`, `/icon-192.png`, `/icon-512.png`, `/manifest.webmanifest` | beim Entwickeln ausgeliefert, beim Bauen geschrieben |

Ändert sich das Produkt, startet der Entwicklungsserver neu. Favicon, Symbole und Manifest
hängen mit `?v=<Prüfsumme>` an (`PUBLIC_BRAND_VERSION`) — Browser halten Favicons sonst
hartnäckig fest und zeigen nach einem Logowechsel das alte.

In der **Kopfzeile** steht ab `sm` das Bild-Text-Logo (`logoLight`/`logoDark`), am Handy nur das
Zeichen (`icon`/`iconDark`).

## In den Einstellungen ändern

Unter **Einstellungen → Darstellung** (nur Admins, gilt für alle, wirkt sofort):

- **Logo:** hell, dunkel und das Zeichen — legt sich über das des Produkts; „Zurücksetzen“ holt
  es zurück. Ein eigenes Zeichen ersetzt auch das Favicon im Tab. Lädt man nur ein helles Logo
  hoch, gilt es auch im Dunkeln.
- **Hintergrundbilder:** für die **Anmeldeseite** und das **Dashboard**, je eins für **hell** und
  eins für **dunkel** (`…_background`, `…_background_dark`). Fehlt eins, gilt das andere für
  beide Modi; ohne beide gibt es keins. Gezeichnet von `BackgroundImage.svelte`
  (`core/frontend/design/brand/`). Auf dem Bild bekommen Logo (Anmeldung) und Kopfzeile (Dashboard) Milchglas, damit sie
  lesbar bleiben.
- **Dashboard-Hintergrund in allen Apps:** das Dashboard-Bild liegt hinter jeder App (die Shell
  zeichnet es), mit einem Schleier (`bg-background/55`) für Überschriften. Umrandete
  Knöpfe bekommen dann eine eigene Milchglas-Fläche (Klasse `app-background` am
  Wurzelelement, Regel in `app.css`); die Seitenleisten sind immer eine Fläche wie die Tabellen.
- **Flächen leicht durchsichtig:** Karten und Tabellen (`bg-card`) lassen das Bild durchscheinen,
  mit Milchglas — die Klasse `translucent` am Wurzelelement, die Regel in `app.css`
  (`@layer utilities`). Eine Fläche in einer Fläche (Liste im Kasten, `bg-muted/40` in der Karte)
  färbt dann nicht noch einmal ein — jeder Kasten sieht aus wie eine Tabelle. Beide Schalter
  gelten für alle (`/api/brand/options`).

Am Server `core/backend/platform/brand_api.py` (`/api/brand`): Lesen ohne Anmeldung (die
Anmeldeseite braucht es), ändern nur Admins. Nur PNG, JPEG, WebP — erkannt am Inhalt; **kein
SVG**, weil eine SVG-Datei Skripte enthalten kann. Logos höchstens 2 MB, Hintergründe 8 MB.
Abgelegt in `DATA_DIR/brand/`, jede Datei mit eigener Version in der Adresse. Im Browser:
`core/frontend/design/brand/brandState.svelte.ts` (`brand`, `refreshBrand`), die Einstellungen in
`core/frontend/platform/BrandSettings.svelte`. Noch nicht in der Sicherung.

## Regeln

- **Logo und Zeichen aus `brand`** (`brandState`), nicht aus `BRAND` — sonst greift ein in den
  Einstellungen hochgeladenes nicht.
- **Nie den Namen fest schreiben** — weder „modulstack.app“ noch „WebSuite“. Im Markup
  `{BRAND.name}`, in Texten `{brand}`.
- **„modulstack.app“ bleibt, wo der Core gemeint ist:** Einstellungen → Über („Core: modulstack.app
  1.0.2“, `CORE_NAME`), „braucht Core 1.3“ bei den Modulen, und unter Einstellungen → Über → Rechtliches mit Urhebervermerk (geschützt durch
  `licenses/ADDITIONAL-TERMS.md` 7(b)). Der Fuß jeder Seite nennt nur die Marke und die Lizenz
  („<Name> · freie Software unter der GNU AGPL … Ohne Gewährleistung.“, seit 23.10.2026).
- **Farbe aus `brand`:** etwa `"color": "#0077ED"` (und wahlweise `"color_dark"`, sonst aufgehellt) wird
  `--brand`/`--brand-dark` und damit die Vorgabe der Akzentfarbe „Blau“ (`--primary`). Nur
  Hex-Farben. In Komponenten nie die Markenfarbe selbst, immer die Tokens (`bg-primary` …).
- **Neue Werte für `app.html`** (`%sveltekit.env.…%`) in `src/env.ts` anmelden — sonst bleiben sie
  seit SvelteKit 3 leer.
- Noch nicht aus dem Produkt: Store- und Update-Kanal
  ([Marke aus dem Produkt](../roadmap/v1-3/index.md#marke-aus-dem-produkt)).

