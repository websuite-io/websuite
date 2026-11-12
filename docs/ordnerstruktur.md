# Ordnerstruktur

**Stand:** 17. Oktober 2026, mit Core 1.0: Routen im Modul, Module installierbar. Der Code liegt so, wie das [White Paper](index.md#ordnerstruktur)
es zeichnet: der **Core** in `core/`, jedes **Modul** in `modules/<name>/`, seine
**Erweiterungen** darin in `modules/<name>/extensions/`, die **Produkte** in `products/`. Wer die Ordner
sieht, versteht die Architektur — und eine Prüfung im Build sorgt dafür, dass das so bleibt.

```text
modulstack/
├── core/                         der Core - in jedem Produkt dabei
│   ├── core.json                 Version des Core (requires_core prüft dagegen)
│   ├── backend/
│   │   ├── manage.py
│   │   ├── config/               settings, urls, wsgi, asgi
│   │   ├── database/             Owned, Table, /api/db
│   │   ├── accounts/             /api/auth: anmelden, abmelden, me, Passwort
│   │   ├── registry/             Registry, activation.py (Produkt lesen), state.py (modules.json), Schichtprüfung
│   │   ├── installer/            Modulpakete: manifest.py (Türschwelle), runner.py (Installieren, Deinstallieren)
│   │   ├── outbound/             HTTP-Client nach aussen (httpx), Protokoll der Aufrufe
│   │   └── platform/             Django-App "core": Einstellungen, Sicherung, Konto, API-Instanz, Schlüssel, Module
│   ├── frontend/
│   │   ├── design/               Tokens (Namen), Helligkeit, Akzent, Design-Editor, Toaster - was das Design steuert
│   │   │   └── brand/            das Logo: Bildzeichen, Schriftzug hell und dunkel
│   │   ├── shell/                Rahmen, App-Menü, Seitenliste, Modul-Registry, Übersicht, Meldungen
│   │   ├── auth/                 Anmeldung, Passwort
│   │   ├── api/                  apiFetch, Datenschicht, CSRF, Konto, Module
│   │   │   └── testing/          das Test-Doppel der Datenschicht
│   │   └── platform/             Einstellungsseite, Sicherung, Geräte, Schnittstellen, Module
│   ├── designs/                  Design-Pakete: die Gestaltung, vom Produkt gewählt (`#design/…`, Core 1.3.12)
│   │   └── standard/             app.css, ui/ (die shadcn-Komponenten), Hint, InfoHint, PageShell …
│   ├── extensions/               Erweiterungen des Core (`core.<name>`), schaltbar
│   │   └── mcp/                  /mcp für KI-Assistenten, OAuth für claude.ai (`core.mcp`)
│   ├── tools/                    Prüfungen, Routen spiegeln, Module packen, Skizzen-Generator, MkDocs-Hook
│   └── data/                     Datenbank, Dateien, modules.json, Aufträge, Papierkorb (nicht im Git)
├── modules/
│   ├── scripts/                  „Skript üben"
│   │   ├── module.json           Name, Version, Stufe (stage: beta), requires_core, depends_on, Rechte, …
│   │   ├── backend/              Django-App "scripts": Modelle, Tabellen, Medien, Sicherung
│   │   ├── frontend/
│   │   │   ├── components/
│   │   │   ├── lib/              Lernlogik, Einstellungen, alles Rechenbare
│   │   │   ├── pages/
│   │   │   ├── test/             Test-Hilfen und Fixtures
│   │   │   └── module.ts
│   │   ├── routes/               die Adressen des Moduls (/scripts/…), nach src/routes/(module)/ gespiegelt
│   │   ├── public/               öffentliche Schnittstelle - Skriptbaum und Laden für das CRM
│   │   └── extensions/           Erweiterungen des Moduls (bei Skript heute keine)
│   ├── dashboard/                „Dashboard“ - System-Modul, die Startseite mit Widgets
│   ├── desktop/                  „Desktop“ - System-Modul, Fenster und Taskleiste
│   ├── libreworkspace/           „Server“ - Libre Workspace: Apps, Zustand, Aufgaben
│   │   ├── backend/              spricht mit der Erweiterung (Server zu Server, Schlüssel)
│   │   ├── frontend/             Seiten und Widgets
│   │   └── server/               Fremdcode: die Erweiterung, eigener Dienst auf dem Server
│   │                             von Libre Workspace - nicht in pytest, Schichtprüfung, Paket
│   └── crm/                      „CRM“ - Organisationen, Kontakte, Leads, Chronik
│       ├── module.json           depends_on: scripts
│       ├── backend/              Django-App "crm": gemeinsame Tabellen, Chronik, Sicherung
│       ├── frontend/             Leads, Detailansichten, Anrufansicht, Handy-Liste
│       └── routes/               /crm/…
├── products/
│   └── websuite/
│       └── product.json          welche Module laufen
├── docs/                         diese Doku: Home, Frontend und Backend (Core), Module, Roadmap (Core)
├── src/                          die SvelteKit-Hülle: app.html, Routen des Core, modules.ts;
│                                 src/routes/(module)/ ist erzeugt (nicht im Git)
├── static/                       Favicon und andere Dateien, die unverändert ausgeliefert werden
├── dist/                         erzeugt, nicht im Git: Modulpakete (npm run pack)
└── build/                        erzeugt, nicht im Git: build/app (App), build/docs (Doku)
```

**Was sonst im Hauptordner liegt**, liegt dort, weil das jeweilige Werkzeug genau dort sucht:
`package.json`, `vite.config.ts` (mit den Einstellungen von SvelteKit), `vitest.config.ts`, `tsconfig.json`
(npm, SvelteKit und Vite, Tests, TypeScript), `pytest.ini`, `components.json` (der
shadcn-Befehl), `dev.sh`, `README.md`. `src/` und `static/` bleiben aus demselben
Grund an der Wurzel: SvelteKit erwartet sie dort, und der Umweg über `kit.files` ist veraltet.
Was npm, SvelteKit und Python selbst anlegen (`node_modules`, `.svelte-kit`, `.venv`, `build`),
blendet `.vscode/settings.json` im Editor aus.

**Innerhalb eines Bereichs gibt es keine weiteren Unterordner**, solange er überschaubar ist:
eine Datei je Sache, direkt im Bereich. Unterordner nur, wo ein Werkzeug sie verlangt (shadcn
in `designs/standard/ui/`, Django in `migrations/`) oder wo es sonst unübersichtlich würde (die rund
fünfzig Dateien der Lernlogik in `lib/`).

## Die Regeln

| Wer | darf importieren aus | nie aus |
|---|---|---|
| **Core** (`core/`) | sich selbst | Modulen (samt ihren Erweiterungen), `src/` |
| **Modul** (`modules/<m>/` ohne `extensions/`) | dem Core, sich selbst, `modules/<d>/public/` eines Moduls in `depends_on` | anderen Modulen sonst, Erweiterungen — auch den eigenen |
| **Erweiterung** (`modules/<m>/extensions/<e>/`) | dem Core, sich selbst, `public/` ihres Moduls und dessen Abhängigkeiten | anderen Erweiterungen, Modulcode ausserhalb von `public/` |
| **Produkt-Hülle** (`src/`) | allem | — |

Geprüft wird das an zwei Stellen, ohne Ausnahmeliste:

- **Frontend:** `core/tools/check-layers.mjs`, Teil von `npm run check`.
- **Backend:** `core/backend/registry/test_layers.py`, Teil von `pytest`.

## Wie ein Modul eingeschaltet wird

Nicht im Code, sondern im Produkt. `products/<name>/product.json` nennt die Module, mit denen
es ausgeliefert wird. Was danach installiert, deinstalliert oder abgeschaltet wurde, steht in
`DATA_DIR/modules.json` und geht vor — siehe [Module verwalten](backend/module-verwalten.md):

```json
{ "name": "websuite", "aliases": ["modulstack_app"], "modules": ["dashboard", "scripts", "crm"], "extensions": [] }
```

- **Backend:** [`activation.py`](../core/backend/registry/activation.py) liest das Produkt
  und jede `module.json`, **bevor** Django startet. Es prüft `requires_core` gegen
  `core/core.json`, `depends_on` gegen die aktiven Module und schliesst Kreise aus — und hängt
  die Module in Abhängigkeitsreihenfolge an `INSTALLED_APPS`. Passt etwas nicht, startet der
  Server nicht und nennt den Grund.
- **Frontend:** [`src/modules.ts`](../src/modules.ts) liest dasselbe Produkt und ruft
  `register()` jeder `modules/<name>/frontend/module.ts`. Das App-Menü, die Übersicht und
  die Einstellungsseite zeigen dann, was angemeldet ist.

Gewählt wird das Produkt mit `MODULSTACK_PRODUCT` (Backend) und `VITE_MODULSTACK_PRODUCT`
(Frontend); ohne Angabe das einzige Produkt unter `products/`; frühere Namen stehen unter `aliases` (`modulstack_app` → `websuite`, 23.10.2026). Ein Produkt ganz ohne Module startet auch —
mit Anmeldung, Einstellungen, Sicherung und sonst nichts.

## Was ein Modul an seinem Eintrag mitbringt

| Hälfte | Wo | Was |
|---|---|---|
| Backend | `modules/<m>/backend/apps.py`, `ready()` | Tabellen, Endpunkte, Sicherungsbeitrag (mit `file_stats` für die Grössenschätzung), MCP-Werkzeuge |
| Frontend | `modules/<m>/frontend/module.ts`, `register()` | Name, Symbol, Pfad, Unterpunkte, **Einstellungen** (`settings`, gezeichnet auf einer Seite des Moduls), **Tabellennamen der Sicherung** (`backupLabels`) |

Die Einstellungen eines Moduls kennt der Core nicht: das Modul beschreibt seine Felder,
Vorgaben und Abschnitte, und die Einstellungsseite rechnet damit — siehe
[Design und Einstellungen](frontend/design.md).

## Erweiterungen

Eine Erweiterung gehört zu **genau einem** Modul und liegt in dessen Ordner, unter
`modules/<modul>/extensions/<erweiterung>/`, mit eigener `extension.json` und eigener Version.
Warum Funktionen als Erweiterungen gebaut werden: [Funktionen als Erweiterungen](konzept/erweiterungen.md).

```text
modules/<modul>/extensions/
└── <erweiterung>/
    ├── extension.json
    ├── backend/
    └── frontend/
```

- **Die Erweiterungen kommen im Paket des Moduls mit.** Ein Update ersetzt alles in
  `modules/<modul>/`, auch die mitgebrachten Erweiterungen; was nur auf dem Server liegt (von
  Hand hochgeladen), bleibt stehen. Wer ein Modul entfernt, löscht einen Ordner.
- Die Erweiterung importiert aus dem Core, aus sich selbst und aus `public/` ihres Moduls und
  der Module, von denen dieses abhängt — nie aus dem übrigen Modulcode, nie aus einer anderen
  Erweiterung. Der Modulcode importiert nie aus seinen Erweiterungen.
- Sie bringt ihre Tabellen mit eigenem Präfix und eigenen Migrationen mit, damit sie sich
  sauber entfernen lässt.

**Geladen** werden Erweiterungen seit Core 1.3. Installiert ist, was im Ordner liegt
(`extension.json` mit `module`, `version`, `requires_core`, `requires_module`, `depends_on`).
Nennt `depends_on` ein Modul, das nicht aktiv ist, wird sie nicht geladen; ist es aus, ruht sie:

- **Backend:** eine Django-App mit dem Label `<modul>_<name>`
- **Frontend:** `frontend/extension.ts` meldet sich wie ein Modul an, als `<modul>.<name>` und
  unsichtbar (`kind: 'system'`, `extends`)
- **Seiten:** `routes/` der Erweiterung wird unter `/<modul>/` gespiegelt wie die des Moduls
  (`sync-routes.mjs`); `pages` in `extension.ts` sperrt sie, solange sie aus ist
- **Schalten:** in den Einstellungen des Moduls (`ModuleExtensions.svelte`), gespeichert wie
  bei Modulen in `modules.json`. Ist das Modul aus, ist es auch die Erweiterung.

`product.json` darf Erweiterungen nennen, die das Produkt ausliefert. Sie müssen dann im
Ordner liegen. Die erste Erweiterung ist `dashboard.zitat`.

### Erweiterungen des Core

Seit Core 1.3.1 hat auch der Core Erweiterungen, nach demselben Muster: `core/extensions/<name>/`,
`extension.json` mit `"module": "core"`, Kennung `core.<name>`, Django-App
`core.extensions.<name>.backend` mit dem Label `core_<name>`, Frontend über
`frontend/extension.ts` (in `src/modules.ts` geladen). Sie kommen mit dem Core, sind von Haus aus
an, lassen sich unter Einstellungen → Module und Apps → „Erweiterungen des Core“ ausschalten und
nicht deinstallieren. Welche Teile des Core Erweiterungen werden, steht im Plan
[Core und WebSuite trennen](roadmap/v1-3-2/core-und-websuite.md#core-oder-core-erweiterung-bestätigt-am-24102026);
die erste ist MCP (`core.mcp`).

- Der Core importiert nie aus seinen Erweiterungen; sie melden sich an (Registry). Eine
  Erweiterung des Core importiert nur aus dem Core und aus sich selbst; Module importieren nie
  aus ihr. Beides prüfen `check-layers.mjs` und `test_layers.py`.
- Adressen außerhalb von `/api` (etwa `/mcp`, `/oauth/…`) meldet eine Erweiterung mit
  `register_urls(…, module="core.<name>")` an; ist sie aus, antworten sie mit 404
  (`platform/url_gate.py`). Für `/api` gilt wie bei Modulen `register_router`.

### Erweiterungen des Produkts

Ebenso ein Produkt: `products/<produkt>/extensions/<name>/`, `extension.json` mit `"module":
"<produkt>"`, Kennung `<produkt>.<name>`, Django-App `products.<produkt>.extensions.<name>.backend`
(Label `<produkt>_<name>`), Frontend über `frontend/extension.ts` — geladen werden nur die des
laufenden Produkts. Sie sind **Pflicht**: immer an, ohne Schalter, auch ein Eintrag in
`modules.json` schaltet sie nicht ab; fehlt ihnen ein Modul aus `depends_on`, startet die App nicht.
Sie laden zuletzt, nach allen Modulen, und richten das Produkt ein (Texte, Vorgaben, Marke —
Stufe 4 des Plans [Core und WebSuite trennen](roadmap/v1-3-2/core-und-websuite.md#stufen)).
Sie importieren aus dem Core, aus sich selbst und aus `public/` der Module; niemand sonst
importiert aus ihnen.

**Was noch fehlt:** Erweiterungspunkte im engeren Sinn (Hooks). `module.json` führt sie unter
`extension_points`, die Liste ist überall leer. Erweiterungen tragen heute über dieselben
Verträge bei wie Module (Widgets, Fenster, Steckplätze, Store-Quellen, Router).

## Drei Abweichungen vom White Paper

**`src/routes/` bleibt.** SvelteKit kennt genau einen Routenordner. Die Seiten selbst liegen im
Core oder im Modul (`pages/`); in `src/routes/` steht je Adresse nur ein Einzeiler, der sie
einbindet. Die Einzeiler der Module liegen seit Core 1.0 im Modul (`modules/<name>/routes/`)
und werden nach `src/routes/(module)/` gespiegelt (`core/tools/sync-routes.mjs`). `src/` ist
damit die Hülle des Produkts — das Einzige, was alles kennen darf.

**Der Frontend-Core hat fünf Bereiche statt drei.** Zu `design`, `shell` und `auth` kommen
`api` (die Datenschicht) und `platform` (Einstellungen, Sicherung, Geräte) — derselbe Schnitt
wie im Backend.

**`tools/` liegt unter `core/`.** Im White Paper steht es auf oberster Ebene. Hier liegt im
Hauptordner nur, was für die Software zählt — Core, Module, Produkte — und die
Doku; Prüfungen und Generatoren gehören zum Core, ebenso die Daten des Betriebs (`core/data/`).

## Wo die Daten liegen

`core/data/db.sqlite3` und `core/data/media/` — fest eingetragen in `settings.py`, nicht relativ
zu dessen Lage, damit ein Umzug des Codes nie still auf einen leeren Ordner zeigt.
`MODULSTACK_DATA_DIR` legt beides woanders hin — für den Server, und für einen Probelauf gegen
eine Kopie der Datenbank. Die Django-Labels bleiben `core` und `scripts`; daran hängen
Tabellennamen und Migrationen, deshalb hat der Umzug keine Zeile in der Datenbank verändert.
