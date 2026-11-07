# Version 1.0.2 — was der Desktop vom Core braucht

**Status:** ✅ fertig (17. Oktober 2026). Setzt [1.0.1](../v1-0-1/index.md) voraus.

Für das Modul [Desktop](../../module/desktop/index.md) zieht der Core die
[Fensterarten aus 1.3](../v1-3/index.md#fensterarten) vor, dazu zwei Steckplätze in der
Kopfzeile aus [1.2](../v1-2/index.md#steckplätze-in-der-hülle). Phase 2 von
[WebSuite zusammenführen](../v1-3/websuite.md#phasen). Nichts davon hängt am Server.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Fensterarten anmelden](#fensterarten-anmelden) | Stunden | Desktop, später libreworkspace | ✅ |
| [Fenster-Zustand im Core](#fenster-zustand-im-core) | ein Tag | Desktop, alle, die Fenster öffnen | ✅ |
| [Steckplätze `header-start`, `header-end`, `overlay`](#steckplätze-header-start-header-end-overlay) | Stunden | Desktop | ✅ |
| [Eingebettete Seiten](#eingebettete-seiten) | Stunden | Desktop | ✅ |
| [Seite im Fenster öffnen](#seite-im-fenster-öffnen) | Stunden | App-Menü, Dashboard | ✅ |

**Entschieden (17. Oktober 2026):**

- Fenster und Taskleiste gibt es **auf jeder Seite**, nicht nur auf dem Dashboard. Offene
  Fenster bleiben, wenn man im App-Menü die App wechselt.
- Die **Taskleiste steht in der Kopfzeile**, nicht unten. Eine Fusszeile gibt es nicht.
- **Links und Support** sind ein eigener Punkt links in der Kopfzeile (seit 17.10.2026 rechts
  als „Support“, siehe [1.3](../v1-3/index.md#app-umschalter-wie-in-nextcloud)).
- Eine App-Seite öffnet im Fenster als **iframe auf die eigene Route**.

## Fensterarten anmelden

Wie Widgets ([1.0.1](../v1-0-1/index.md#widgets-anmelden)): Ein Modul meldet in
`register()` `windows: WindowDefinition[]` an. Der Vertrag steht in
`core/frontend/shell/windows.ts`:

| Feld | Bedeutung |
|---|---|
| `kind` | `<modul>.<name>`, eindeutig; wie bei Widgets beginnt er mit der Kennung des Moduls |
| `title` | Vorgabe für die Titelleiste |
| `icon` | ein Name aus `ICON_NAMES`, für die Taskleiste |
| `load` | `() => import(…)`, erst beim Öffnen geladen |
| `size` | Vorgabe `{ width, height }` |
| `opensPages` | höchstens eine Art: sie zeigt eine Seite der App (siehe [unten](#seite-im-fenster-öffnen)) |

Die Komponente bekommt `{ params, setTitle, close }`. `collectWindows` prüft Vorsilbe und
Doppelte und wirft sonst `WindowRegistryError`, wie `collectWidgets`. Die Registry bekommt
`modules.windows`, gelesen nur aus eingeschalteten Modulen.

**Fertig, wenn** ein Modul eine Fensterart anmeldet und ein Test die Regeln für Vorsilbe und
Doppelte prüft.

✅ **Erledigt:** `core/frontend/shell/windows.ts`, `modules.windows`, Tests in `windows.test.ts`.
Dazu kam ein zweites Merkmal, `opensLinks`, für fremde Adressen (`windows.openLink()`). So muss
auch die Link-Kachel des Dashboards die Fensterart des Desktops nicht beim Namen kennen.

## Fenster-Zustand im Core

Wer ein Fenster öffnen will (das App-Menü, eine Kachel, später libreworkspace), soll kein
Modul importieren müssen. Deshalb liegt der Zustand im Core, gezeichnet wird im Desktop.

- `core/frontend/shell/windowManager.svelte.ts`: übernommen aus WebSuite
  (`src/lib/windows/manager.svelte.ts`). Er bietet `open`, `toggle`, `close`, `focus`,
  `minimize`, `present`, `toggleMaximize` und `setGeometry`. Ein Fenster ist
  `{ id, kind, title, params, x, y, width, height, state, z }`. Die Felder `url`, `appId` und
  `section` von WebSuite werden zu `params`.
- **Arbeitsfläche unter der Kopfzeile** statt über einer Taskleiste: Ein Fenster bleibt
  unterhalb der Kopfzeile (48 px, `h-12`; bis 1.3 waren es 56 px), und seine Titelleiste bleibt erreichbar.
- Die Rechnung (zentrieren, begrenzen, z-Reihenfolge) steht als reine Funktionen in
  `windowGeometry.ts`. Unter `environment: 'node'` lassen sich `$state`-Module nicht testen,
  darum ziehen die 28 Tests aus WebSuite dorthin um.
- Es gibt keine Speicherung: Nach einem Neuladen sind die Fenster zu, wie in WebSuite.
- `windows.available` ist wahr, wenn ein Modul den Steckplatz `overlay` belegt. Ohne Desktop
  öffnet nichts ein Fenster.

✅ **Erledigt:** `core/frontend/shell/windowManager.svelte.ts` mit dem Stapel `WindowStack` aus
`windows.ts`. Die 28 Tests aus WebSuite sind übernommen, dazu weitere für `params`, die kleine
Fläche und Folgendes, was neu hinzukam: Ein neues Fenster rückt um 32 px versetzt auf, wenn an
seiner Stelle schon eines liegt (in WebSuite lagen zwei gleich grosse genau übereinander). Beim
Abmelden gehen alle Fenster zu.

## Steckplätze `header-start`, `header-end`, `overlay`

`SlotName` wird um drei Namen erweitert. Bisher zeichnet die Hülle keinen Steckplatz selbst
(`home` liest `DashboardPage.svelte`). Neu ist darum `SlotOutlet.svelte`: lädt die
Komponente, zeichnet nichts, solange sie lädt, und meldet einen Fehler nur in der Konsole,
damit die Kopfzeile nie bricht.

| Steckplatz | Wo in `Shell.svelte` | Desktop füllt ihn mit |
|---|---|---|
| `header-start` | gleich rechts vom App-Knopf | Links und Support |
| `header-end` | vor Konto und Glocke | Taskleiste |
| `overlay` | nach dem Seiteninhalt, `fixed` unter der Kopfzeile | Fensterebene |

**Ebenen:** Die Kopfzeile bleibt `z-50` und Dialoge bleiben darüber. Die Fensterebene liegt
auf `z-45`, also über der Speicherleiste der Einstellungen (`z-40`). Innerhalb der Ebene zählen
die Fenster 1…n.

✅ **Erledigt:** `SlotOutlet.svelte` und drei Stellen in `Shell.svelte`. Belegt kein Modul einen
Steckplatz, bleibt sein Platz leer.

## Eingebettete Seiten

Läuft die App in einem iframe derselben Herkunft (`window.self !== window.top`), zeichnet die
Hülle weder Kopfzeile noch `overlay`. Eine App-Seite im Fenster zeigt so nur ihren Inhalt,
und Fenster stecken nie in Fenstern. Die Anmeldung gilt im iframe ebenso, weil das
Sitzungs-Cookie dasselbe ist.

✅ **Erledigt:** `isEmbedded()` im Fenster-Zustand. Im Browser geprüft: CRM im Fenster zeigt
keine Kopfzeile.

## Seite im Fenster öffnen

`windows.openPage({ href, title, icon })` öffnet die Seite in der Fensterart mit
`opensPages`. Gibt es keine, navigiert es einfach dorthin. Der Core kennt dabei kein Modul,
nur das Merkmal. Das **App-Menü** bekommt neben jeder App einen kleinen Knopf „Im Fenster
öffnen“, wenn `windows.available` ist.

**Fertig, wenn** mit Desktop eine App aus dem App-Menü im Fenster aufgeht und ohne Desktop
nichts davon zu sehen ist; `npm run check`, `npm test`, `pytest` grün; `core.json` auf 1.0.2.

✅ **Erledigt:** Im Browser durchgeklickt (Headless-Chrome): Aus dem App-Menü öffnen CRM und
Skripte im Fenster. Ist der Desktop abgeschaltet, gibt es weder Knopf noch Fensterebene.
`npm run check`, 427 Vitest-Tests, 371 pytest-Tests und der Build sind grün.
