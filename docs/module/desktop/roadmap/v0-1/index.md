# Desktop 0.1 — Fenster, Taskleiste, Links und Support

**Status:** ✅ fertig (17. Oktober 2026). Braucht [Core 1.0.2](../../../../roadmap/v1-0-2/index.md) (Fensterarten,
Steckplätze `header-start`, `header-end`, `overlay`). Teil von
[WebSuite zusammenführen](../../../../roadmap/v1-3/websuite.md) (Phase 2).

Übernommen aus dem WebSuite-Frontend (`src/lib/windows/`, `components/Window.svelte`,
`WindowLayer.svelte`, `Taskbar.svelte`, `StatusBar.svelte`). Was dort an Libre Workspace
hängt (App-Fenster, Aufgaben-Center, CPU/RAM/Platte), bringt später das Modul
[libreworkspace](../../../libreworkspace/index.md) als eigene Fensterarten und Widgets.

| Punkt | Status |
|---|---|
| [Modul anlegen](#modul-anlegen) | ✅ |
| [Fensterebene](#fensterebene) | ✅ |
| [Fensterarten `desktop.page` und `desktop.link`](#fensterarten-desktoppage-und-desktoplink) | ✅ |
| [Taskleiste in der Kopfzeile](#taskleiste-in-der-kopfzeile) | ✅ |
| [Links und Support](#links-und-support) | ✅ |
| [Kacheln des Dashboards im Fenster](#kacheln-des-dashboards-im-fenster) | ✅ |

**Entschieden (17. Oktober 2026):** Der Desktop **erweitert** das Dashboard. Es bleibt eine
Startseite, und das App-Menü bleibt. Fenster gibt es auf jeder Seite. Die Taskleiste steht in
der Kopfzeile, Links und Support stehen als eigener Punkt links in der Kopfzeile. Eine
Statusleiste unten gibt es nicht.

## Modul anlegen

`modules/desktop/` wie `modules/dashboard/`, mit diesen Teilen:

- `module.json`: `kind: "system"`, `requires_core: ">=1.0.2,<2.0"`
- Lizenzdateien
- `backend/` als Django-App `desktop`
- `frontend/module.ts`

Im Produkt (`products/websuite/product.json`) wird `desktop` eingeschaltet. Die
Kennung `desktop` kommt zu `RESERVED_IDS` im Installer, wie `dashboard`.

✅ **Erledigt.** Einen Sicherungsbeitrag gibt es nicht: Die Sicherung trägt die Zeilen eines
Kontos, Links und Support gehören aber der Instanz.

## Fensterebene

Füllt `overlay`. Sie zeichnet `windowManager.visible` und sucht die Komponente jeder Art in
`modules.windows`, statt einer festen Liste wie in WebSuite (`WindowLayer.svelte`). Ist das
Modul einer Art ausgeschaltet, zeigt das Fenster „Nicht verfügbar“. `Window.svelte` wird aus
WebSuite übernommen:

- verschieben und Grösse ändern mit Pointer Events, mit 8 Griffen
- Doppelklick auf die Titelleiste maximiert
- minimieren, schliessen
- unter 640 px Vollbild unter der Kopfzeile
- Escape schliesst das Fenster, das vorne liegt (neu)

Ein Fehler beim Zeichnen bleibt im Fenster (`svelte:boundary`).

✅ **Erledigt.** Neu dazu: Ein Klick in das iframe eines Fensters holt es nach vorn. Das gilt
nur, wenn der Zeiger darüber steht, denn ein Menü, das sich schliesst, gibt den Fokus an das
iframe zurück, das ihn vorher hatte. Escape wirkt nur, wenn der Fokus im Fenster steht und
nicht im iframe.

## Fensterarten `desktop.page` und `desktop.link`

- **`desktop.page`** (`opensPages`) zeigt eine Seite der App im iframe, zum Beispiel `/crm`.
  Die eingebettete Hülle blendet Kopfzeile und Fenster aus
  ([Core 1.0.2](../../../../roadmap/v1-0-2/index.md#eingebettete-seiten)). Als Titel dient der
  Name der App. Ein Klick auf den Titel öffnet die Seite im Tab.
- **`desktop.link`** zeigt eine fremde Adresse im iframe, aus `IframeApp.svelte`. Eine Karte
  über dem Titel zeigt die Adresse, und ein Tab ist der Ausweg, wenn die Seite keine Rahmen
  erlaubt.

✅ **Erledigt.** `desktop.link` trägt `opensLinks` (Core 1.0.2). Statt einer Karte über dem
Titel nennt ein Tooltip die Adresse.

## Taskleiste in der Kopfzeile

Füllt `header-end`. Ab `md` zeigt jedes offene Fenster einen Knopf (ab `lg` mit Titel), mit
dem Strich darunter für offen, minimiert oder vorne. Ein Klick verhält sich wie in Windows
(`toggle`). Unter `md` gibt es einen Knopf „Fenster (n)“ mit Liste. Angeheftete Apps kommen
nicht in die Taskleiste, weil das App-Menü sie schon zeigt.

✅ **Erledigt.**

## Links und Support

Füllt `header-start`: ein Knopf (Rettungsring) mit einer Karte. **Geändert (17.10.2026):** Der
Knopf steht jetzt rechts im Steckplatz `header-end` neben der Taskleiste
(`HeaderEnd.svelte`) und heisst ausgeschrieben „Support“ – wie in Nextcloud bleibt links nur
Logo und App-Umschalter. Sie zeigt die Links der
Instanz und den Support mit Ansprechpartner, E-Mail, Telefon, Erreichbarkeit und Seite, wie
in der Statusleiste von WebSuite. Die Angaben gelten für die ganze Instanz und nicht je
Benutzer:

- **Backend:** eine Tabelle `desktop_links` und eine Zeile Support (`desktop_support`),
  angemeldet mit Tabellennamen und Sicherungsbeitrag in `apps.py` `ready()`
- **Schnittstelle:** `GET /api/desktop/footer` für alle Angemeldeten, `PUT` nur `is_staff`
- **Einstellungen:** ein Reiter „Desktop“ zum Bearbeiten, für Administratoren

Ohne Links und Support zeigt der Knopf einen Hinweis, wo man sie einträgt (Admins), sonst
nichts.

✅ **Erledigt.** **Abweichung:** Bearbeitet wird nicht in einem Einstellungsreiter, sondern
über „Bearbeiten“ im Menü selbst, in einem Dialog. Die Modul-Einstellungen des Core gelten je
Konto, diese Angaben aber für alle. Am Server sind nur `https://`, `http://`, `mailto:`,
`tel:` und eigene Pfade erlaubt, höchstens 20 Links.

## Kacheln des Dashboards im Fenster

Im Menü der App- und Link-Kacheln steht „Im Fenster öffnen“ (über `windows.openPage` bzw.
`windows.openLink`), sobald `windows.available` ist. Das ist eine Änderung am Dashboard, also
**Dashboard 0.1.1** mit `requires_core: ">=1.0.2"`.

✅ **Erledigt:** ein kleiner Knopf neben dem Pfeil der Kachel (`Tile.svelte`, `onwindow`).

**Fertig, wenn:**

- CRM und Skript aus dem App-Menü und vom Dashboard im Fenster aufgehen
- Fenster beim Wechsel der App offen bleiben
- die Taskleiste sie zeigt
- Links und Support sich bearbeiten lassen
- die App ohne Desktop aussieht wie heute
- `npm run check`, `npm test`, `pytest` grün sind

✅ **Erledigt:** Alle Punkte sind in Headless-Chrome durchgeklickt, auch am Handy (390 px)
und mit abgeschaltetem Desktop.
