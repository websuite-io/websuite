# Module verwalten

Seit [Core 1.0](../roadmap/v1-0/index.md) lassen sich Module im Betrieb ein- und ausschalten,
installieren und deinstallieren — unter **Einstellungen → Module**, nur als Administrator
(`is_staff`) und nur mit Sitzung.

| | Wirkt | Neustart | Daten |
|---|---|---|---|
| **Ausschalten** | sofort | nein | bleiben |
| **Einschalten** | sofort | nein | sind wieder da |
| **Installieren** | nach rund 20 s Bauen | ja, wenige Sekunden | neue Tabellen |
| **Deinstallieren** | nach rund 20 s Bauen | ja, wenige Sekunden | bleiben, oder mit getipptem Namen gelöscht |

## Eingebaut oder Community

Seit [Core 1.3.9](../roadmap/v1-3-9/index.md) liegen alle Module der WebSuite im Repository der
WebSuite. **Eingebaut** ist, was das Produkt ausliefert — die Liste `modules` in `product.json`
(`Product.shipped`). Es kommt **nur mit dem Release** (Server: `modulstack-update`, Docker: neues
Image); der Store lädt es nie und schaltet es nur ein und aus. **Community** ist alles andere: aus
einer Quelle des Store (Katalog, Git-Repository) oder hochgeladen.

| | Eingebaut | Community |
|---|---|---|
| Code | im Baum, mit dem Release | aus einem Paket, `DATA_DIR/packages/` |
| Update | mit dem Update der WebSuite | aus seiner Quelle, einzeln, mit Kanal |
| Paket mit diesem Namen | **abgelehnt** (installieren, aktualisieren, wiedereinspielen) | erlaubt |
| Erweiterungspaket dafür | **abgelehnt** — eigenes Modul mit `depends_on` | erlaubt (hochladen) |
| Deinstallieren | Code bleibt im Baum, „Einrichten“ nimmt es wieder auf | Ordner → Papierkorb |

## Welche Module laufen

`products/<name>/product.json` ist die Zusammenstellung, mit der ein Produkt ausgeliefert
wird. Was danach geändert wurde, steht in **`DATA_DIR/modules.json`**:

```json
{ "modules": ["scripts", "crm"], "disabled": ["crm"], "removed": ["tickets"] }
```

- **`modules`** entscheidet beim Start, was in `INSTALLED_APPS` kommt
  ([`activation.py`](../../core/backend/registry/activation.py)). Fehlt die Datei, gilt das
  Produkt; geschrieben wird sie erst bei der ersten Änderung, atomar, die vorige Fassung bleibt
  als `modules.json.prev`.
- **`removed`** sind Module des Produkts, die deinstalliert wurden. Jedes andere Modul des
  Produkts kommt dazu, auch wenn die Datei es nicht nennt — so lädt ein Modul, das später ins
  Produkt aufgenommen wird (seit Core 1.0.1).
- **`disabled`** wird bei **jeder Anfrage** gelesen (zwischengespeichert nach Änderungszeit,
  [`state.py`](../../core/backend/registry/state.py)). Darum braucht Schalten keinen Neustart.

Eine Datei und keine Tabelle, weil `settings.py` sie lesen muss, bevor Django steht.

## Ausschalten: die Tür

Ein abgeschaltetes Modul bleibt geladen — Registry, Tabellen und Migrationen unberührt. Was es
unerreichbar macht:

| Wo | Was |
|---|---|
| [`module_gate.py`](../../core/backend/platform/module_gate.py) (Middleware) | `/api/db/<tabelle>` einer Tabelle des Moduls und `/api/<prefix>` seiner Router → 404 mit Kopf `X-Modulstack-Module-Disabled: <name>` |
| [`mcp/server.py`](../../core/extensions/mcp/backend/server.py) | seine Werkzeuge fehlen in `tools/list` und lassen sich nicht aufrufen |
| [`settings_api.py`](../../core/backend/platform/settings_api.py) | seine Einstellungen werden nicht geschrieben (409) |
| Oberfläche | App-Menü und Übersicht blenden es aus (`modules.setAvailable` in der Registry); seine Seiten zeigen einen Hinweis |

Die **Sicherung** exportiert weiter alles — ausgeschaltet heisst nicht weg.

Ausschalten wird abgelehnt, solange ein eingeschaltetes Modul das Modul in `depends_on` nennt;
Einschalten, solange eine Abhängigkeit aus ist. Die Meldung nennt die Namen. `depends_on` darf
auch eine Erweiterung des Core nennen (`core.webhooks`, seit Core 1.3.2): sie ist da, wenn sie unter
`core/extensions/` liegt; ausschalten lässt sie sich erst, wenn kein eingeschaltetes Modul und keine
eingeschaltete Erweiterung sie mehr nennt.

## Das Paket

Ein Paket ist **der Inhalt eines Modulordners als ZIP** — `module.json` an der Wurzel — oder
der Inhalt eines Erweiterungsordners mit `extension.json`. Gepackt wird mit

```bash
npm run pack -- scripts              # → dist/scripts-0.8.1.zip
npm run pack -- dashboard/zitat      # → dist/dashboard.zitat-0.1.0.zip
```

Ein Modulpaket enthält seine Erweiterungen (`extensions/`), denn sie kommen mit dem Modul
([Grundsatz](../konzept/erweiterungen.md)), aber nicht `server/`. Ein Paket nur mit einer
Erweiterung lässt sich weiter packen und unter Einstellungen hochladen, etwa für eine Anpassung
bei einem Kunden; der Store bietet keine an.

ohne `__pycache__`, `*.pyc`, `node_modules` und versteckte Dateien. Beschrieben wird es mit
derselben `module.json` wie ein eingebautes Modul, dazu:

- **`npm_dependencies`** — die npm-Pakete, die das Modul importiert. Mitgebracht werden sie
  nicht: der Core muss sie in `package.json` haben (so wie Python-Pakete auch). Die
  Schichtprüfung (`npm run check`) meldet jeden Import, der hier fehlt.
- **`python_dependencies`** (Core 1.3.8) — die Python-Pakete, die das Modul importiert, etwa `["nh3"]` bei Mail.
  Ebenso nicht mitgebracht: der Server muss sie haben (`core/backend/requirements.txt`), sonst lehnt der
  Installer das Modul ab. Ein Paket aus fremder Quelle installiert der Server nie von selbst.
- **`never_embedded`** (Core 1.3.8) — Seiten, die nie im Rahmen einer fremden Seite laufen dürfen
  (Clickjacking), etwa `["/kundenportal"]` für ein Portal, das ins Internet geht. Nur Pfade des Moduls
  (`/<name>` oder darunter); `core/deploy/linux/install.sh` schreibt daraus die Regel in den
  Caddy-Block (`never_embedded.py`), der Rest der App bleibt einbettbar (Libre Workspace).
- **`routes/`** — die Adressen des Moduls, siehe unten.

## Installieren

Installiert wird im [Store](../module/store/index.md): aus einer Community-Quelle (Katalog,
Git-Repository) oder als hochgeladenes Paket. Ohne Store bleibt das Hochladen in **Einstellungen →
Module**. Jeder Weg endet in `enqueue_package` mit denselben Prüfungen; der Auftrag trägt die
Herkunft (`origin`), die nach dem Einspielen in `DATA_DIR/packages/index.json` steht. Der Server legt einen Auftrag
an (`DATA_DIR/jobs/<id>.json`, daneben das Paket und ein Protokoll) und startet ihn in einem
eigenen, losgelösten Prozess (`manage.py run_module_job <id>`). Die Seite fragt ihn jede
Sekunde ab. Es läuft immer nur einer (`DATA_DIR/jobs/.lock`).

| Schritt | Was | Wenn es scheitert |
|---|---|---|
| prüfen | Archiv vor dem Entpacken (Pfadausbruch, Symlinks, ZIP-Bombe), `module.json` nach den Regeln des Starts, Name frei und **nicht der eines eingebauten Moduls**, `requires_core`, `depends_on`, `npm_dependencies`, Rechte (`permissions`), `backend/apps.py` mit dem Namen als `label` | nichts ist passiert |
| entpacken | nach `modules/.<name>.partial`, dann an seinen Platz `modules/<name>` | Ordner → Papierkorb |
| bauen | `npm run build` nach `build/app-next` | Neubau weg |
| eintragen | `modules.json` um das Modul ergänzen | alte Fassung zurück |
| migrieren | `manage.py migrate` in einem eigenen Prozess mit dem neuen Stand | alles oben |
| probestart | `manage.py check` in einem eigenen Prozess | `migrate <name> zero`, dann alles oben |
| neustart | `build/app-next` → `build/app` (alt → `build/app-prev`), Neustart anfordern | — |

Bis zum letzten Schritt merkt der laufende Server nichts. Fertig ist der Auftrag, wenn der
neue Prozess das Modul geladen hat; die Seite lädt dann neu, damit der Browser die neue
Oberfläche bekommt. Während des Neustarts zeigt das [Verbindungs-Banner](../frontend/design.md#meldungen)
blau „Server startet neu …“.

**Ein Modul, das erst unter Last scheitert**, fängt der Probestart nicht. Dann: ausschalten.

**Eine Erweiterung** kommt nach `modules/<modul>/extensions/<name>/`. Geprüft wird zusätzlich:
Ihr Modul ist installiert, ist **kein eingebautes Modul** (dessen Erweiterungen kommen mit der
WebSuite) und passt zu `requires_module`, und `backend/apps.py` hat das Label `<modul>_<name>`.
„Eintragen“ entfällt, denn installiert ist sie, weil ihr Ordner da ist.

**Ein eingebautes Modul wieder einrichten** (`POST /api/store/builtin/<name>/setup`): Auftrag
`install` ohne Paket — prüfen, bauen, eintragen, migrieren, Probestart, Neustart; „entpacken“ entfällt,
der Code liegt im Baum.

## Aktualisieren

Der Auftrag `update` (aus dem Store oder `POST /api/modules/update`) — nur für Community-Module; ein
eingebautes Modul aktualisiert sich mit der WebSuite:

| Schritt | Was | Wenn es scheitert |
|---|---|---|
| prüfen | wie beim Installieren, aber es muss installiert sein und die Version eine andere | nichts ist passiert |
| austauschen | neu entpacken; die Erweiterungen aus dem Paket ersetzen die alten, nur hier liegende bleiben; der alte Ordner → `DATA_DIR/trash/<name>-vor-<version>-<zeit>` | alter Ordner zurück |
| bauen, migrieren, probestart, neustart | wie beim Installieren | alter Ordner zurück |

Fertig ist der Auftrag, wenn der neue Prozess die neue Version geladen hat. Daten und
Einstellungen bleiben. Neue Migrationen laufen vorwärts und werden beim Zurückrollen **nicht**
zurückgenommen.

Nach jedem erfolgreichen Installieren oder Aktualisieren liegt das geprüfte Paket in
`DATA_DIR/packages/<kennung>.zip` (`installer/kept.py`, beim Deinstallieren vergessen). Ein
Update der WebSuite setzt `modules/` auf den Stand des Release zurück (ein Container startet mit dem
Baum seines Images) und spielt danach jedes dieser Pakete wieder ein, das neuer ist — die
Community-Module bleiben also, und die Oberfläche wird mit ihnen neu gebaut
([Einzel-Updates](../roadmap/v1-3-2/einzel-updates.md), Stufe 6).

**Der Baum gewinnt** (Core 1.3.9): ein gemerktes Paket eines eingebauten Moduls — aus der Zeit, als
der Store Module der WebSuite einzeln lud — wird nicht mehr eingespielt, sondern beim ersten Update
oder Start danach nach `DATA_DIR/trash/paket-<name>-eingebaut-<zeit>.zip` gelegt und aus dem Index
genommen. Das ist die Migration; sie braucht keinen Handgriff. Eine früher hochgeladene Erweiterung
eines eingebauten Moduls kommt nur zurück, wenn der Baum sie nicht selbst mitbringt.

## Deinstallieren

| Schritt | Was |
|---|---|
| prüfen | kein installiertes Modul braucht es |
| abschalten | sofort; scheitert danach etwas, bleibt es installiert, aber aus |
| tabellen | nur mit Häkchen und getipptem Namen: `migrate <name> zero`, solange der Code noch da ist, und seine Einstellungen löschen |
| austragen | aus `modules.json`, Ordner → `DATA_DIR/trash/<name>-deinstalliert-<zeit>` (ein eingebautes Modul behält seinen Ordner) |
| bauen, probestart, neustart | wie beim Installieren |

Ohne Häkchen bleiben die Tabellen und ihre Einträge in `django_migrations` — eine neue
Installation desselben Moduls findet die Daten wieder.

Eine Erweiterung deinstalliert `POST /api/modules/<modul>/extensions/<name>/uninstall`, mit
denselben Schritten. Zum Löschen der Tabellen tippt man `<modul>.<name>`.

**Offen:** Die Dateien eines Moduls im Medienordner (Aufnahmen) bleiben auch beim Löschen der
Tabellen liegen; der Core weiss nicht, welche Dateien zu welchem Modul gehören.

## Stellschrauben für den Betrieb

| Variable | Vorgabe | Wofür |
|---|---|---|
| `MODULSTACK_BUILD_CMD` | `npm run build` | womit gebaut wird; leer: nicht bauen (Server ohne Node) |
| `MODULSTACK_RESTART_FILE` | — | auf dem Server (`install.sh`): diese Datei schreiben, `modulstack-restart.path` startet neu — ohne sudo |
| `MODULSTACK_RESTART_CMD` | — | sonst ein Befehl, der die App neu startet; ohne beides wird `settings.py` angefasst, und `runserver` lädt neu |
| `MODULSTACK_BUILD_DIR` | `build/app` | wohin SvelteKit baut; der Installer setzt `build/app-next` |

Für den Server aus [1.1](../roadmap/v1-1/index.md) heisst das: Node muss auf dem Server sein
(oder im Container), und `MODULSTACK_RESTART_CMD` muss gesetzt werden.

## Routen der Module

SvelteKit kennt genau einen Routenordner. Ein Modul legt seine Routen in
`modules/<name>/routes/` ab, [`sync-routes.mjs`](../../core/tools/sync-routes.mjs) spiegelt sie
nach `src/routes/(module)/<name>/` (erzeugt, nicht im Git) — beim Start von Vite, bei jeder
Änderung und vor `npm run check`. Die Adresse beginnt also immer mit dem Namen des Moduls.
Routendateien importieren nur über `#modules/…` und `#core/…`, nie relativ, weil sie kopiert
werden; der Typprüfer liest die Kopien.

## Module veröffentlichen

**Module der WebSuite werden nicht einzeln veröffentlicht** (seit [Core 1.3.9](../roadmap/v1-3-9/index.md)):
ihre Versionen stehen in `module.json` und reisen mit dem Release der WebSuite (`npm run release`,
[Betrieb](betrieb.md)). `npm run module:release` und die Repositories `modulstack-<name>-modul`
sind entfallen.

## Community-Pakete bauen

Für Module, die nicht zur WebSuite gehören — eines Kunden, aus der Community — baut
[`core/tools/package-module.mjs`](../../core/tools/package-module.mjs) ein Paket aus einem beliebigen
Modulordner, ohne Annahme über ein Repository:

```bash
npm run module:package -- ../kunde_mueller                    # dist/kunde_mueller-0.1.0.zip, SHA-256, Inhaltsprüfsumme
npm run module:package -- ../kunde_mueller --sign             # dazu .websuite/paket.sig (für eine Git-Quelle)
npm run module:package -- ../kunde_mueller --katalog ../katalog/katalog.json --url https://…/kunde_mueller-0.1.0.zip --sign
```

- Ein Name unter `modules/`, den ein Produkt ausliefert, wird abgelehnt — das reist mit dem Release.
- **`--sign`** signiert die **Inhaltsliste** (je Datei `<sha256>  <pfad>`, sortiert) mit dem Schlüssel
  aus `MODULSTACK_SIGNING_KEY` (Zweck `modulstack-paket`) und legt die Signatur als
  `.websuite/paket.sig` in den Ordner. Danach committen und taggen (`v0.1.0`): die Datei ist versteckt
  und gehört nicht zum Paket, also bleibt die Inhaltsliste gleich. Der Store rechnet sie aus dem
  Archiv des Tags genauso (`sources.content_manifest`).
- **`--katalog`** trägt die Version in eine `katalog.json` ein (die neueste oben); ohne `--url` liegt
  das Paket daneben, mit relativer Adresse. Mit `--sign` wird auch der Katalog signiert.

Der Core versteht Versionen mit Stufe überall: für `requires_core` zählt `1.5.0-beta.2` als
`1.5.0`, beim Sortieren gilt Alpha < Beta < Release (`activation.version_key`, im Store `_vkey`).

## Katalog signieren

Der Katalog nennt die Prüfsumme jedes Pakets — eine gültige **Signatur** auf ihm sichert also auch
die Pakete. Nur aus einer Quelle, die eine Signatur verlangt und gültig signiert ist, spielt ein Server
**nachts von selbst** ein (für den Katalog des Betreibers: „Nachts automatisch aktualisieren“);
von Hand geht es auch ohne, mit Hinweis im Store. `MODULSTACK_STORE_REQUIRE_SIGNATURE=1` in den
Einstellungen des Servers lässt einen unsignierten Katalog gar nicht gelten.

Einmal einrichten (auf dem Mac, der freigibt):

```bash
ssh-keygen -t ed25519 -C release@websuite -f ~/.ssh/modulstack-release   # mit Passphrase
cat ~/.ssh/modulstack-release.pub
```

Den öffentlichen Schlüssel in [`core/keys/allowed_signers`](../../core/keys/allowed_signers)
eintragen und committen — so kennt ihn jeder Server mit dem nächsten Update:

```text
release@websuite namespaces="modulstack-katalog" ssh-ed25519 AAAAC3Nza… release@websuite
```

Danach signiert `npm run module:package -- … --katalog … --sign` den Katalog (Schlüssel aus
`MODULSTACK_SIGNING_KEY`, Vorgabe `~/.ssh/modulstack-release`); von Hand:
`npm run katalog:sign -- ../katalog/katalog.json`. Eine Community-Quelle kann statt dieses Schlüssels
einen eigenen nennen (Einstellungen des Store); dann gilt nur er für sie. Die Signatur liegt als `katalog.json.sig`
daneben und wird mit hochgeladen. Geprüft wird mit `ssh-keygen -Y verify`
(`core/backend/platform/signatures.py`); der private Schlüssel verlässt den Mac nie.

## Freigabe für Gruppen

Ein Modul kann nur für bestimmte Gruppen freigegeben sein: Einstellungen → Module, der Knopf
„alle“ in der Zeile. Gespeichert wird in `DATA_DIR/module_access.json`
([`registry/access.py`](../../core/backend/registry/access.py)), nicht in `modules.json` —
eine Freigabe ist keine Installation und rollt beim Rückweg des Installers nicht mit.

| Wer | sieht ein freigegebenes Modul |
|---|---|
| Administrator (`is_staff`) | immer |
| Konto in einer der Gruppen | ja |
| alle anderen | nein: nicht im Menü, 403 an der Tür, nicht in MCP |

Die Gruppen ordnet man unter Einstellungen → Gruppen zu; bei Anmeldung über Libre Workspace
kommen sie von dort ([Anmeldung](anmeldung.md)).

