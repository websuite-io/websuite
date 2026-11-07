# Version 1.0.1 — was das Dashboard vom Core braucht

**Status:** ✅ fertig (17. Oktober 2026). Setzt [1.0](../v1-0/index.md) voraus.

Für das [Dashboard-Modul](../../module/dashboard/index.md) zieht der Core zwei Punkte aus
[1.2](../v1-2/index.md) vor und bekommt einen neuen: den Vertrag für Widgets. Vor dem Server
([1.1](../v1-1/index.md)), weil nichts davon am Server hängt.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Zwei Arten von Modulen](#zwei-arten-von-modulen) | Stunden | Dashboard | ✅ |
| [Steckplatz `home`](#steckplatz-home) | Stunden | Dashboard | ✅ |
| [Widgets anmelden](#widgets-anmelden) | ein Tag | Dashboard, Skript, CRM | ✅ |
| [UI-Bausteine und Diagrammfarben](#ui-bausteine-und-diagrammfarben) | Stunden | Dashboard | ✅ |
| [Neue Module des Produkts trotz `modules.json`](#neue-module-des-produkts-trotz-modulesjson) | Stunden | alle | ✅ |

## Zwei Arten von Modulen

✅ **Erledigt**, vorgezogen aus [1.2](../v1-2/index.md#zwei-arten-von-modulen): `module.json`
kennt `kind: "app" | "system"` (Vorgabe `app`), geprüft beim Start und beim Installieren
(`activation.parse_module`). Im Frontend steht `kind` am Registry-Eintrag; `modules.all`,
App-Menü und Übersicht zeigen nur Apps, ein System-Modul hat kein `href` und markiert keine
Adresse. Einstellungen → Module zeigt es mit dem Zeichen „System“.

## Steckplatz `home`

✅ **Erledigt**, vorgezogen aus [1.2](../v1-2/index.md#steckplätze-in-der-hülle) — nur `home`,
die Kopfzeile (`header`) bleibt dort. Ein Modul meldet `slots: { home: () => import(…) }` an;
`/dashboard` zeigt dessen Komponente (`modules.slot('home')`), sonst den schlichten Ersatz
mit den Apps als Karten. Abgeschaltet oder deinstalliert, fällt die Startseite auf den Ersatz
zurück.

## Widgets anmelden

✅ **Erledigt:** Der Vertrag steht in
[`core/frontend/shell/widgets.ts`](../../../core/frontend/shell/widgets.ts), gemeldet wird am
Registry-Eintrag (`widgets: [...]`), gelesen über `modules.widgets`. Ein Widget nennt Typ
(`<modul>.<name>`, eindeutig, sonst laut abgelehnt), Titel, Symbol, Familie, passende Grössen
(S/M/L im Raster aus zwölf Spalten), eine Komponente, die erst bei Bedarf geladen wird,
Einstellungsfelder, Vorgaben, `requires: 'staff'` und `sample` (Beispieldaten). Die
Komponente bekommt `config`, `size`, `editing`, `report` (Zustand für die Kopfzeile) und
`setConfig`. Dazu `frame: 'bare'` (Kachel ohne Kopfzeile), `variants()` (fertig eingestellte
Einträge im Katalog) und Auswahlfelder, deren Optionen zur Laufzeit entstehen. Im
Symbolkatalog neu: `Link` und `Globe`. Beschrieben unter [Module anmelden](../../frontend/module.md#widgets).

Dazu liefert `/api/auth/me` jetzt `is_staff`, damit die Oberfläche weiss, was sie einem
Administrator anbietet — geprüft wird weiter am Server.

## UI-Bausteine und Diagrammfarben

✅ **Erledigt:** aus shadcn-svelte `chart` (mit `layerchart` 2.5.1, fest), `command`,
`scroll-area`, `context-menu`, und die Teile von `dialog`, neben dem eigenen `ConfirmDialog`
im selben Ordner. Neue Tokens `--chart-1` bis `--chart-5`, abgeleitet: die Akzentfarbe, dann
die Zustandsfarben — Diagramme gehen mit jedem Design und mit Hell und Dunkel.

## Neue Module des Produkts trotz `modules.json`

✅ **Erledigt** — gefunden beim Einbauen des Dashboards: Gab es `DATA_DIR/modules.json`
schon, galt nur, was dort stand; ein Modul, das später ins Produkt kam, wurde nie geladen.
Jetzt merkt sich die Datei unter `removed`, was deinstalliert wurde, und jedes andere Modul
des Produkts kommt dazu. Siehe [Module verwalten](../../backend/module-verwalten.md).
