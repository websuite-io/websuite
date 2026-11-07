# Version 1.0 — Module installieren, deinstallieren, ein- und ausschalten

**Status:** ✅ fertig (17. Oktober 2026). Setzt [0.8](../v0-8/index.md) voraus.

Module lassen sich im Betrieb verwalten: als ZIP installieren und deinstallieren, ohne
Neustart ein- und ausschalten. Gebaut nach dem **Mittelweg** (entschieden am 17. Oktober
2026): Das Paket enthält den **Quelltext** eines Moduls, der Server baut ihn mit dem Core
zusammen und startet neu. Der Lader zur Laufzeit aus dem [Plugin-Plan](plugins.md) (fertig
gebautes JavaScript, SDK, Import-Map, geteilte Svelte-Laufzeit) ist zurückgestellt —
warum, steht dort unter [Teil B](plugins.md#teil-b--der-durchstich). Der Abgleich des CRM
mit NocoDB steht unter [CRM 0.3](../../module/crm/roadmap/v0-3/index.md).

Wie es im Betrieb abläuft — Zustandsdatei, Schritte, Rückweg — steht unter
[Module verwalten](../../backend/module-verwalten.md).

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Aufräumen: die alte Kopie unter `src/lib/`](#aufräumen-die-alte-kopie-unter-srclib) | Minuten | alle | ✅ |
| [Meldungen im Core](#meldungen-im-core) | ein Tag | alle | ✅ |
| [Module ein- und ausschalten](#module-ein--und-ausschalten) | ein bis zwei Tage | alle | ✅ |
| [Routen gehören dem Modul](#routen-gehören-dem-modul) | Stunden | alle | ✅ |
| [Installieren](#installieren) | zwei bis drei Tage | alle | ✅ |
| [Deinstallieren](#deinstallieren) | ein Tag | alle | ✅ |
| [„Skript üben“ als Paket](#skript-üben-als-paket) | Stunden | [Skript 0.8.1](../../module/skript/roadmap/v0-8-1/index.md) | ✅ |

## Aufräumen: die alte Kopie unter `src/lib/`

✅ **Erledigt** (17. Oktober 2026): `src/lib/` (268 Dateien), `src/app.css` und
`tools/palette-audit.mjs` an der Wurzel waren der Stand vor dem Umzug nach `core/` und
`modules/` — nichts importierte sie, aber ihre 22 Testdateien liefen mit und der Typprüfer
las sie. Entfernt, `npm test` prüft wieder nur, was gilt.

## Meldungen im Core

✅ **Erledigt** (17. Oktober 2026):

- **`ui/alert`** hat neben `default` die Varianten `destructive`, `warning`, `success` und
  `info` — getönte Fläche, passender Rand, aus den Tokens in `app.css`, Hell und Dunkel.
- **Ein Weg zum Server:** `apiFetch()` in `core/frontend/api/http.ts`. Jede Anfrage des Core
  geht hindurch; er meldet `down` (kein Netz, 502–504), `up` und abgeschaltete Module.
  Nebenbei behoben: eine HTML-Fehlerseite vom Proxy ergab „Unexpected token <“ statt einer
  Meldung.
- **Verbindungs-Banner** (`ConnectionBanner.svelte`) oben in der Mitte: **rot**, wenn die
  Verbindung abbricht (mit „Erneut“), **grün** für drei Sekunden, wenn sie wieder steht,
  **blau** bei einem angekündigten Neustart. Ist die Verbindung weg, fragt es selbst
  `/api/health` (neu, ohne Anmeldung) — erst alle 2, nach einer halben Minute alle 5 Sekunden.
- **„Neue Fassung verfügbar“** (`UpdateNotice.svelte`): SvelteKit fragt jede Minute
  `_app/version.json` (`kit.version.pollInterval`), die Shell bietet „Neu laden“ an.
- **Fehlergrenze** um den Inhalt in `Shell.svelte` (`<svelte:boundary>`) und eine
  Fehlerseite (`src/routes/+error.svelte`): eine Seite, die beim Zeichnen wirft, nimmt
  Kopfzeile und App-Menü nicht mehr mit.

Geprüft mit Tests (`http.test.ts`, `connectionState.test.ts`, `/api/health`) und im Browser:
offline → rotes Banner, online → grünes, verschwindet nach drei Sekunden; unbekannte
Adresse → Fehlerseite.

**Gefunden dabei:** `app.html` setzt fürs erste Zeichnen eine feste Hintergrundfarbe an
`<html>` und nahm sie nie weg. Kam „dunkel“ erst vom Konto, blieb unter kurzen Seiten ein
heller Streifen. Die Shell entfernt die Farbe jetzt, sobald das CSS da ist.

## Module ein- und ausschalten

✅ **Erledigt** (17. Oktober 2026), vorgezogen aus [1.2](../v1-2/index.md#module-und-erweiterungen-abschalten).
**Einstellungen → Module** zeigt jedes Modul mit Schalter, Version und Abhängigkeiten.
Schalten wirkt **sofort und ohne Neustart**: das Modul bleibt geladen, seine Daten bleiben,
nur erreicht es keine Anfrage mehr, und App-Menü und Übersicht blenden es aus. Ruft man seine
Seite auf, steht dort ein Hinweis.

- Der Zustand steht in `DATA_DIR/modules.json` (`core/backend/registry/state.py`) — eine
  Datei, weil `settings.py` sie vor Django liest; fehlt sie, gilt das Produkt.
- Die Tür ist eine Middleware (`core/backend/platform/module_gate.py`) für `/api/db/<tabelle>`
  und die Router der Module; MCP filtert seine Werkzeuge selbst, die Einstellungen eines
  abgeschalteten Moduls werden nicht geschrieben. Die Sicherung exportiert weiter alles.
- Was ein eingeschaltetes Modul braucht, lässt sich nicht ausschalten; der Schalter sagt, wer
  es braucht. Schalten darf nur ein Administrator (`is_staff`), nur mit Sitzung.
- Neu im Baukasten: `ui/switch`.

Damit sind die offenen Fragen aus 1.2 beantwortet: **für die ganze Instanz**, **nur
Administratoren**, **ohne Neustart**. Erweiterungen bleiben in 1.2, sie haben noch keinen Lader.

Geprüft mit Tests (`test_state.py`, `test_modules_api.py`, MCP) und im Browser: CRM aus →
weg aus App-Menü und Übersicht, `/crm` zeigt den Hinweis, ein → zurück; Skript lässt sich
nicht ausschalten, solange das CRM an ist.

## Routen gehören dem Modul

✅ **Erledigt** (17. Oktober 2026): SvelteKit kennt nur `src/routes/`. Die Routen der Module
liegen jetzt in `modules/<name>/routes/` und werden von `core/tools/sync-routes.mjs` nach
`src/routes/(module)/<name>/` gespiegelt (erzeugt, nicht im Git) — beim Start von Vite, bei
jeder Änderung und vor `npm run check`. Ein Modul kann so nur Adressen unter seinem eigenen
Namen belegen, und ein installiertes Modul ist erreichbar, ohne dass jemand `src/` anfasst.
Routendateien importieren nur über Aliase; relative Importe lehnt das Werkzeug ab.

## Installieren

✅ **Erledigt** (17. Oktober 2026). Ein **Paket ist ein Modulordner als ZIP**, beschrieben mit
derselben `module.json` wie ein eingebautes Modul. `npm run pack -- <name>` packt es. In
**Einstellungen → Module → Paket wählen…** hochgeladen, läuft ein Auftrag in einem eigenen
Prozess:

**prüfen → entpacken → bauen → eintragen → migrieren → probestart → neustart**

Der laufende Server merkt bis zum letzten Schritt nichts: gebaut wird nach `build/app-next`,
Migration und Probestart (`manage.py check`) laufen in eigenen Prozessen mit dem neuen Stand.
Scheitert etwas, wird zurückgerollt — Ordner in den Papierkorb, Zustandsdatei zurück, neue
Tabellen wieder weg. Erst dann wird das neue Frontend eingeschoben und der Neustart
angefordert. Die Seite zeigt die Schritte, kündigt den Neustart blau an und lädt neu, sobald
der neue Server das Modul hat.

- **Die Türschwelle** (`core/backend/installer/manifest.py`) prüft wie bisher das Archiv vor
  dem Entpacken (Pfadausbruch, Symlinks, ZIP-Bombe) und jetzt `module.json` nach denselben
  Regeln wie beim Start (`activation.parse_module`) — dazu `requires_core`, `depends_on`, den
  Aufbau (`backend/apps.py` mit dem Namen als `label`) und **`npm_dependencies`**: ein Modul
  bringt keine npm-Pakete mit, der Core muss sie haben. Die Schichtprüfung hält die Liste
  ehrlich — ein Import, der dort fehlt, ist ein Fehler.
- `svelte` und `apiVersion` im Manifest entfallen: gebaut wird gemeinsam, also gibt es keine
  zweite Svelte-Laufzeit.
- Nur ein Auftrag zur Zeit; nur Administratoren; vor dem Hochladen der Satz, dass ein Modul
  eigenen Code auf dem Server ausführt.

**Abweichung vom Plan:** Vorgesehen war ein Start-Wächter in `settings.py`, der nach einem
gescheiterten Neustart zurückrollt. Gebaut ist stattdessen der **Probestart vor dem
Neustart** — scheitert er, wird der laufende Server gar nicht erst angefasst. Ein Modul, das
erst unter Last scheitert, fängt das nicht; dagegen hilft das Ausschalten.

Geprüft mit Tests (`test_runner.py`: Ablauf, Rückweg beim Bauen und beim Probestart, böses
Paket, belegter Name) und mit einem Minimalmodul `hello` („Hallo“) über die Oberfläche: hochgeladen,
in rund 20 Sekunden gebaut, migriert, neu gestartet, im App-Menü und unter `/hello`
erreichbar.

## Deinstallieren

✅ **Erledigt** (17. Oktober 2026): Papierkorb-Knopf je Modul. Der Dialog fragt, ob die Daten
mitgehen; dafür tippt man den Namen des Moduls, und der Server prüft ihn noch einmal.

**prüfen → abschalten → [tabellen] → austragen → bauen → probestart → neustart**

Abgelehnt, solange ein installiertes Modul es braucht (Skript erst nach dem CRM). Ohne
Häkchen bleiben die Tabellen — bei einer neuen Installation sind die Daten wieder da. Der
Ordner kommt in den Papierkorb des Datenordners (`DATA_DIR/trash/`), nicht ins Nichts.

**Offen:** Die Dateien eines Moduls im Medienordner (Aufnahmen) bleiben auch beim Löschen der
Tabellen liegen — der Core weiss nicht, welche Dateien zu welchem Modul gehören.

## „Skript üben“ als Paket

✅ **Erledigt** (17. Oktober 2026) als [Skript 0.8.1](../../module/skript/roadmap/v0-8-1/index.md):
die Routen im Modul, `npm_dependencies` in `module.json`. Die Core-Tests prüfen ohne Skript und
CRM (eigene Testwerkzeuge in `test_mcp.py`, keine festen Tabellennamen in `test_registry.py`).

**Probe** gegen eine Kopie der Datenbank: CRM und Skript deinstalliert (Tabellen behalten) —
der Core lief und baute ganz ohne Module. Das CRM-Paket vor dem Skript wurde abgelehnt
(„braucht 'scripts'“), danach beide aus `dist/*.zip` installiert: Dateien identisch mit
vorher, alle Skripte wieder da.

Anders als im Plugin-Plan erhofft wandern damit **keine** Megabytes aus dem Core: ONNX-WASM
gehört schon zum Modul, Monaco zum Core (Design-Editor).
