# Desktop

**Aktuelle Version:** v1.0.0 (Release)

**Status:** ✅ in Betrieb · **Art:** System-Modul · Code: [`modules/desktop/`](../../../modules/desktop/)

Eine Arbeitsfläche für die Module: eine Taskleiste und Fenster, aufbauend auf dem
[Dashboard](../dashboard/index.md) als Einstieg. Das Dashboard mit Widgets, Links und
App-Icons ist seit der Planung von [Core 1.2](../../roadmap/v1-2/index.md) ein eigenes
System-Modul.

## Was dazugehört

- **Fenster** über jeder Seite (Steckplatz `overlay`): verschieben, Grösse ändern,
  minimieren, maximieren. Doppelklick auf die Titelleiste maximiert, Escape schliesst das
  Fenster vorn, ein Klick ins Fenster holt es nach vorn. Unter 640 px Vollbild.
- **Fenster je Konto** (0.4): offene Fenster, Lage und Andocken stehen in den Einstellungen des
  Moduls am Konto (`ModuleSettings`, über `GET`/`PUT /api/desktop/windows`) und sind nach dem
  Neuladen und auf jedem Gerät wieder da. Rechnen und Prüfen: `frontend/lib/persist.ts`, Laden und
  Speichern: `frontend/lib/desktopState.svelte.ts`.
- **Fensterliste** (0.4) mit Zähler hinter den Knöpfen der Taskleiste: jedes Fenster nach vorn oder
  schließen, „Alle schließen“, Tastenkürzel.
- **Ladeanzeige** (0.4) im Fenster einer fremden Seite, nach 8 s „Im Tab öffnen“; der Rahmen hat
  `sandbox` ohne `allow-top-navigation`.
- **Einbetten verboten?** (1.0): zugleich fragt das Fenster den Server (`POST /api/desktop/frame`,
  `backend/frame_api.py`), der die Kopfzeilen der Seite liest (`X-Frame-Options`, `frame-ancestors`).
  Verbietet sie den Rahmen, zeigt das Fenster gleich „Im Tab öffnen“ (oder „Trotzdem laden“). Nur
  Kopfzeilen, nur ins Internet, ohne Abfrage der Adresse, nur mit Sitzung, gebremst, 10 Minuten je
  Host gemerkt; in der Demo zu.
- **Demo-Daten** (1.0): die Demo-Konten haben offene Fenster — Tickets und Organisationen
  nebeneinander angedockt, Kennzahlen minimiert (`backend/demo.py`).
- **Browser-Tests** (1.0): `npm run test:browser -- --nur desktop`
  (`frontend/browser/desktop.browser.mjs`, [Lauf](../../backend/entwicklung.md#browser-tests)).
- **Tastenkürzel** (0.4) mit Alt+Umschalt, `?` für die Übersicht, abschaltbar je Konto
  (`frontend/lib/shortcuts.ts`). **Barrierefrei:** jedes Fenster ist ein nicht-modaler Dialog mit
  Titel, Fokusfalle, Rückkehr des Fokus und Verschieben mit den Pfeiltasten. Für Nutzer:
  [So geht's](hilfe.md).
- **Andocken** wie unter Windows (0.2): beim Ziehen an den linken oder rechten Rand füllt das
  Fenster die Hälfte, in den Ecken ein Viertel, am oberen Rand maximiert es; eine
  durchscheinende Fläche zeigt das Ziel vorher. Oben in der Mitte steht beim Ziehen eine
  kleine Leiste mit Layouts (Hälften, zwei Drittel links oder rechts, Drittel, Viertel) — der
  Bereich unter dem Zeiger wird das Ziel. Dieselben Layouts zeigt ein Menü, wenn die Maus auf
  dem Maximieren-Knopf ruht. Weggezogen bekommt ein angedocktes oder maximiertes Fenster seine
  Grösse zurück. Layouts, deren Bereiche kleiner als 360 × 240 px würden, gibt es nicht; am
  Handy (Vollbild) gar keine. Gerechnet wird in `frontend/lib/snap.ts`, der Zustand steht in
  `frontend/lib/snapState.svelte.ts` (nicht im Core; seit 0.4 mit den Fenstern gespeichert).
- **Fensterarten** `desktop.page` (eine Seite der App im iframe, `opensPages`) und
  `desktop.link` (eine fremde Adresse, `opensLinks`). Ein Klick auf den Titel öffnet die Seite
  im Tab.
- **Taskleiste** in der Kopfzeile (Steckplatz `header-start`): ein Knopf je offenem Fenster,
  ein Klick wie unter Windows. Am Handy nur die Fensterliste mit Zähler.
- **Support** rechts in der Kopfzeile neben der Taskleiste - seit 0.3 die Erweiterung *Links und
  Support* (`desktop.support`, Platz `desktop.header-end`; [Grundsatz](../../konzept/erweiterungen.md)).
  Ein Knopf mit der Aufschrift „Support“: Links der Instanz und eine Support-Karte. Admins
  bearbeiten sie im selben Menü, gespeichert in `desktop_footer`, über `GET`/`PUT /api/desktop/footer`.
  Abgeschaltet verschwindet der Knopf; „Fehler melden“ bleibt im Kontomenü.
- „Im Fenster öffnen“ im App-Menü (Core) und auf den App- und Link-Kacheln des
  [Dashboards](../dashboard/index.md) (0.1.1)

Den Zustand der Fenster hält der Core
([Fensterarten](../../frontend/module.md#fensterarten)). Wer ein Fenster öffnet, kennt dieses
Modul nicht.

Was geplant ist: [Roadmap](roadmap/index.md).

## Entschieden (17.10.2026)

- Der Desktop **erweitert** das Dashboard: eine Startseite, Fenster und Taskleiste darüber.
  Das App-Menü bleibt.
- Widgets und App-Kacheln melden die Module an (seit [Core 1.0.1](../../roadmap/v1-0-1/index.md)).
- Ein Fenster zeigt eine **Fensterart**, die ein Modul anmeldet (eine Modul-Seite, eine App
  von Libre Workspace als iframe …); mehrere nebeneinander. Der Vertrag steht im Core
  ([1.0.2](../../roadmap/v1-0-2/index.md)), das Zeichnen hier.
- Fenster gibt es auf jeder Seite. Die Taskleiste steht in der Kopfzeile, „Support“ rechts
  daneben (bis 17.10.2026 links). Eine Statusleiste unten gibt es nicht.
- Der Fenster-Manager kommt aus dem WebSuite-Frontend — siehe
  [WebSuite zusammenführen](../../roadmap/v1-3/websuite.md).
