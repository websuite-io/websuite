# 1.3.9: Ein Repository

**Status:** ✅ fertig (30.10.2026). Entschieden am 30.10.2026 von Dustin; ersetzt die Trennung in zwei
Repositories aus [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md) (Stufe 8 und was
daran hing) und die Modul-Repositories aus [Module aus eigenen Repositories](../v1-3/repositories.md).

## Neu in dieser Version

- **Neu:** **Ein Repository:** Core, alle Module und die Doku liegen im Repository der WebSuite; die Module kommen mit ihrem Update.
- **Neu:** **In WebSuite enthalten:** der Store zeigt die eigenen Module mit Schalter Ein/Aus und richtet ein deinstalliertes wieder ein.
- **Neu:** **Community-Quellen:** unter Store → Einstellungen einen Katalog oder ein Git-Repository hinterlegen, fremde Module sind als „Community“ markiert.
- **Geändert:** **Kein Modul der WebSuite aus einem Katalog:** ein Paket mit dem Namen eines eigenen Moduls wird abgelehnt.

### Backend

- **Neu:** **`Product.shipped`** und `shipped_modules()`: was das Produkt ausliefert; Installer und `kept.restore` lehnen Pakete mit diesen Namen ab.
- **Neu:** **`npm run module:package`** baut Community-Pakete (ZIP, SHA-256, Inhaltsprüfsumme, Signatur, Katalog); `npm run module:release` entfällt.
- **Neu:** **Herkunft je Paket** (`origin`) in `DATA_DIR/packages/index.json`.

## Entscheidung

> „Ich möchte nicht mehr mehrere Repositories für die Module haben. Alle Module sollen in das
> WebSuite-Repository und von dort aus aktualisiert werden. Es soll aber möglich sein, eigene
> Repositories zu hinterlegen, Community-Repositories, über die man eigene Erweiterungen, eigene
> Module usw. drauflädt — entweder als ZIP oder über ein Repository, worüber das automatisch
> aktualisiert wird. WebSuite selbst soll nur noch ein Repository sein: alle Module samt Code,
> samt Core, alles mit Dokumentation.“ (Dustin, 30.10.2026)

| Frage | Entscheidung |
|---|---|
| Repositories | **Eines:** `websuite-io/websuite` mit `core/`, `modules/`, `products/`, `docs/`. Kein eigenes Repository für den Core, keines je Modul, kein eigener Katalog für die Module von WebSuite. |
| Versionen | Bleiben getrennt gezählt: der Core in `core/core.json` (modulstack.app), WebSuite in `products/websuite/product.json`, jedes Modul in seiner `module.json`. Sie **reisen zusammen** mit dem Release der WebSuite; ein Modul wird nicht mehr einzeln veröffentlicht. |
| Updates der Module von WebSuite | **Nur mit dem Update der WebSuite** (Server: `modulstack-update`, Docker: neues Image). Der Store lädt sie nicht mehr aus einem Katalog. |
| Eingebaute Module im Store | „In WebSuite enthalten“, ein- und ausschaltbar; statt „Aktualisieren“ der Hinweis, dass das Update mit WebSuite kommt. |
| Fremde Module | Über **Community-Quellen** im Store: eine Katalog-Adresse, ein Git-Repository (Tags als Versionen) oder ein hochgeladenes ZIP — deutlich als „Community“ markiert, mit Herkunft. |
| Gleicher Name | **Der Baum gewinnt.** Ein Paket, das wie ein Modul der WebSuite heißt, wird abgelehnt — beim Installieren, Aktualisieren und Wiedereinspielen. Früher aus dem Katalog gemerkte Pakete eingebauter Module legt der Installer beim nächsten Update oder Start in den Papierkorb. |
| Erweiterungen von außen | Nur als **eigenes Modul** mit `depends_on`. Erweiterungen im Ordner eines Moduls kommen nur mit dessen Paket — bei Modulen der WebSuite also mit WebSuite ([Eigene App](../../konzept/eigene-app.md)). |

## Warum

- **Ein Stand, eine Prüfung.** Core, Module und Doku werden zusammen gebaut und getestet
  (`npm run check`, `pytest`, `mkdocs build --strict`); ein Release ist genau dieser Stand. Mit
  Modul-Repositories liefen Verläufe auseinander (`modulstack-crm-modul`, [Einzel-Updates](../v1-3-2/einzel-updates.md)),
  und jedes Modul brauchte Tags, Releases und einen Katalogeintrag.
- **Weniger Wege, weniger Angriffsfläche.** Der Code der WebSuite kommt auf einem Weg auf den
  Server — mit dem Release, das ein Mensch freigibt. Was von außen kommt, geht durch dieselben
  Prüfungen wie ein hochgeladenes Paket und ist als fremd erkennbar.
- **Anpassen bleibt möglich.** Kunden- und Community-Module liegen weiter in eigenen Repositories
  und kommen über den Store — getrennt vom Code der WebSuite, überstehen jedes Update.

## Was weiter gilt

Aus [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md) bleibt alles, was **im Code** trennt —
es hängt nicht an zwei Repositories:

- **Der Core kennt kein Modul** (`check-layers.mjs`, `test_layers.py`), Namen nach [Namen](../../namen.md).
- **Core-Erweiterungen** (`core/extensions/`, `core.<name>`) und **Erweiterungen des Produkts**
  (`products/<produkt>/extensions/`).
- **Produkt-Ordner** `products/<produkt>/` mit `product.json`, eigenem Sicherheitsvertrag und Tests.
- **Der Core allein** startet mit der Vorlage `core/starter/product.json` (ohne Module) — sie bleibt
  im Core, ein Ordner `products/starter/` entsteht nicht.
- **Die Doku** bleibt geteilt nach Ordnern: `mkdocs.core.yml` baut modulstack.app,
  `mkdocs.yml` alles — beide aus demselben Repository.

## Folgen

- `npm run module:release` und die Modul-Repositories entfallen. Neu: `npm run module:package`
  baut ein Paket aus einem beliebigen Modulordner (ZIP, SHA-256, auf Wunsch Signatur und Eintrag in
  einen Katalog) — für Community- und Kunden-Module, ohne Annahme über ein Repository.
- Die Releases bleiben die Tags `v1.3.x` im Repository `websuite` (aus `core/core.json`). Ob der Tag
  künftig der Version von WebSuite folgt, ist eine eigene Frage — nötig ist es für dieses Vorhaben
  nicht (in [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md#der-server-zieht-um) verworfen).
- Der Kanal je Modul und das Einspielen einzelner Module ([Einzel-Updates](../v1-3-2/einzel-updates.md))
  gelten nur noch für Community-Module.
- Forgejo-Repositories, die danach überflüssig sind, archiviert Dustin — siehe
  [Überflüssige Repositories](#überflüssige-repositories).

## Punkte

| Punkt | Für | Aufwand | Status |
|---|---|---|---|
| [Eingebaute Module erkennen](#eingebaute-module-erkennen) — `Product.shipped`, Installer lehnt Pakete mit ihrem Namen ab, Wiedereinspielen überspringt sie | [Store](../../module/store/roadmap/v0-2/index.md), alle | ½ Tag | ✅ (30.10.2026) |
| [Eingebautes Modul wieder einrichten](#eingebautes-modul-wieder-einrichten) — Auftrag ohne Paket, Ordner bleibt beim Deinstallieren | Store | ½ Tag | ✅ (30.10.2026) |
| [Herkunft eines Pakets](#herkunft-eines-pakets) — der Installer merkt sich, woher ein Paket kam | Store | Stunden | ✅ (30.10.2026) |
| [`module:package` statt `module:release`](#modulepackage-statt-modulerelease) | Community, Kunden-Module | ½ Tag | ✅ (30.10.2026) |
| [Community-Quellen](../../module/store/roadmap/v0-2/index.md) — im Modul Store | Store | 2 Tage | ✅ (30.10.2026) |
| [Docker und Server](#docker-und-server) — Module der WebSuite nur aus Image und Release, Community-Module im Volume | alle | Stunden | ✅ (30.10.2026) |
| [Doku nachziehen](#doku-nachziehen) | alle | ½ Tag | ✅ (30.10.2026) |

### Eingebaute Module erkennen

„Eingebaut“ ist, was das Produkt ausliefert: die Liste `modules` in `product.json`
(`Product.shipped`). Der Installer (`installer/runner.py`) lehnt ab:

- ein **Modulpaket** mit dem Namen eines eingebauten Moduls — installieren und aktualisieren
  („kommt mit dem Update der WebSuite“);
- ein **Erweiterungspaket** für ein eingebautes Modul — eigene Erweiterungen werden ein eigenes
  Modul mit `depends_on`.

`installer/kept.py` spielt nach einem Update nur noch Pakete wieder ein, die **nicht** eingebaut
sind. Ein gemerktes Paket eines eingebauten Moduls (aus der Zeit der Einzel-Updates) wandert nach
`DATA_DIR/trash/` und aus `packages/index.json` — das ist die Migration, sie läuft von selbst beim
nächsten Update (`update.sh`) oder Start des Containers (`entrypoint.sh`).

Erledigt: `activation.Product.shipped`, `shipped_modules()`, `runner.check_not_builtin` (installieren,
aktualisieren, Erweiterungen), `kept.restore` mit `_retire`; Tests `test_runner.py`
(`test_ein_paket_mit_dem_namen_eines_eingebauten_moduls_wird_abgelehnt` …), `test_kept.py`
(`test_der_baum_gewinnt_eingebaute_module_kommen_nur_mit_dem_release`).

### Eingebautes Modul wieder einrichten

Bisher kam ein deinstalliertes Modul nur als Paket zurück. Jetzt bleibt der Ordner eines
eingebauten Moduls beim Deinstallieren liegen (der Code gehört zum Release), und ein Auftrag
`install` ohne Paket nimmt es wieder auf: eintragen, bauen, migrieren, Probestart, Neustart.

Erledigt: `runner.install_builtin`, `modules_api.enqueue_builtin`, `POST /api/store/builtin/{name}/setup`
(Administrator, frisch angemeldet), `run_module_job` mit `options.builtin`.

### Herkunft eines Pakets

Der Auftrag trägt `origin` (Quelle, Art, Adresse); nach dem Einspielen steht sie in
`DATA_DIR/packages/index.json`. Der Store zeigt sie am Modul („Community · aus github.com/…“,
„Hochgeladen“).

Erledigt: `kept.remember(…, origin)`, `kept.entries`; Hochladen setzt `{"kind": "upload"}`, der Store
die Quelle.

### `module:package` statt `module:release`

`core/tools/package-module.mjs`: packt einen Modulordner (`--ordner`, Vorgabe `modules/<name>`),
rechnet SHA-256 und die Inhaltsprüfsumme, signiert auf Wunsch (`--sign`, `.websuite/paket.sig` für
Git-Quellen) und trägt die Version in eine `katalog.json` ein (`--katalog`, `--url`). Kein git, kein
Forgejo. `release-module.mjs` entfällt; `release.mjs` (das Release der WebSuite) bleibt.

Erledigt: `package-module.mjs` mit `packFolder`/`contentManifest` aus `pack-module.mjs`; Tests
`packageModule.test.ts` und `test_vom_werkzeug_signiert_vom_store_geprueft` (Werkzeug signiert, Store
prüft). Ein Name eines Produkts unter `modules/` wird abgelehnt.

### Docker und Server

Geprüft: `update.sh` und `entrypoint.sh` rufen beide `kept restore` — mit der neuen Regel kommen
Module der WebSuite nur aus dem Baum (Release, Image), Community-Module aus `DATA_DIR/packages` im
Volume. Test: `installer/test_kept.py`.

Erledigt: geprüft, keine Änderung an `update.sh` und `entrypoint.sh` nötig — beide rufen
`kept restore`, das die Regel jetzt selbst kennt. `README.md` von Docker nachgezogen.

### Doku nachziehen

[Module verwalten](../../backend/module-verwalten.md), [Store](../../module/store/index.md),
[Eigene App](../../konzept/eigene-app.md), [Befehle](../../befehle.md), [Namen](../../namen.md),
die Übersicht der [Module](../../module/index.md) (Spalte Repository), Docker-README.

Erledigt: diese Seiten, dazu [Doku](../../doku.md), Dashboard und Learn (Repository).

## Überflüssige Repositories

Aus Doku und Werkzeug abgeleitet (30.10.2026). Archivieren entscheidet und macht Dustin; der
Code liegt vollständig in `websuite-io/websuite`.

| Repository | War für | Danach |
|---|---|---|
| `websuite-io/modulstack` | der Core allein (Stufe 8, leer angelegt am 23.10.2026) | überflüssig |
| `websuite-io/modulstack-scripts-modul`, `-crm-modul`, `-dashboard-modul`, `-desktop-modul`, `-store-modul`, `-libreworkspace-modul` | je ein Modul, Releases mit Paket für den Katalog | überflüssig |
| `websuite-io/modulstack-katalog` | `katalog.json` mit den Modulen der WebSuite | überflüssig — oder später als erster Community-Katalog |
| `websuite-io/modulstack-workspace-app` | neutrale Ausgabe „Modulstack Workspace“ (entfallen am 20.10.2026) | überflüssig |
| `dustin/Modulstack` (Remote `alt`) | der alte Verlauf vor dem Umzug | überflüssig (war schon zum Archivieren vorgesehen) |

Bleiben: `websuite-io/websuite` (alles), `websuite-io/websuite-frappe` (Image von Frappe, kein Modul),
`github.com/websuite-io/.github` (Schaufenster).
