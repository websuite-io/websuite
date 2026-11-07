# Version 1.3.3 — Backend und Frontend getrennt nutzbar

_Bis 24.10.2026 als 1.5 geplant._

**Status:** ○ geplant. Setzt [1.3.2](../v1-3-2/index.md) voraus (Core, Core-Erweiterungen, eigenes
Repository).

**Gewünscht (23.10.2026):** Der Core ist in **Backend** und **Frontend** geteilt, und beide
funktionieren **unabhängig voneinander**. Wer mit modulstack.app eine App baut, die keinen eigenen
Server braucht, nimmt nur das Frontend (SvelteKit) — ohne Django. Umgekehrt lässt sich das
Backend ohne unsere Oberfläche betreiben.

## Was es heute schon gibt

- **Das Frontend spricht an genau einer Stelle mit dem Server:** jede Anfrage geht durch
  `core/frontend/api/` (22 Dateien), und dort durch `http.ts`. Shell, Fenster, Design, Sprachen und
  Einstellungsseiten rufen den Server nicht selbst. Das ist die Naht, an der getrennt wird.
- **Das Backend ist schon ohne Oberfläche nutzbar:** REST-API (django-ninja, mit OpenAPI),
  API-Schlüssel, MCP, Webhooks. Die Oberfläche liefert Caddy aus, nicht Django.

## Wie es aussieht

| Teil | Enthält | Braucht |
|---|---|---|
| **Frontend** (`core/frontend/`, als npm-Paket) | Shell, Fenster, Kopfzeile, Einstellungen, Design, Sprachen, Registry der Oberfläche, Widgets, Datentabelle | nur SvelteKit |
| **Backend** (`core/backend/`, als Python-Paket) | Anmeldung, Rechte, Sicherheit, Datenbank-API, Verbindungen, Ereignisse, Zeitpläne, Installer | nur Django |
| **Anbindung** (`core/frontend/api/` wird austauschbar) | wie das Frontend an Daten, Anmeldung und Einstellungen kommt | — |

Die Anbindung wird ein **Adapter** mit festen Aufgaben: Anmeldung (wer ist da, an- und abmelden),
Einstellungen je Konto, Daten (`db.from(…)` — gibt es schon), Zustand der Module, Dateien. Zwei
Adapter bringt modulstack.app mit:

| Adapter | Wofür |
|---|---|
| `modulstack` (Vorgabe) | das Backend von modulstack.app — wie heute, mit allen Prüfungen am Server |
| `lokal` | ohne Server: Einstellungen und Daten im Browser, ohne Anmeldung oder mit Anmeldung direkt bei einem OIDC-Anbieter (PKCE im Browser) — für Werkzeuge, Prototypen, Oberflächen zu fremden APIs |

Weitere Adapter (etwa für ein anderes Backend) kann jede App selbst schreiben.

## Wichtig für die Sicherheit

modulstack.app deckt vor allem **Sicherheit** ab — und die sitzt **am Server**: Rechte, frische
Anmeldung, CSRF, Bremse, geprüfte Abrufe nach außen, Geheimnisse der Verbindungen. Eine App nur mit
dem Frontend hat davon nichts. Deshalb:

- Der Adapter `lokal` sagt das deutlich (Hinweis in der Doku und beim Start in der Entwicklung):
  keine Geheimnisse im Browser, keine Rechte, die etwas schützen.
- Die Oberfläche blendet Teile aus, die ohne Backend nichts bedeuten (Rechte, Verbindungen,
  Sicherung, Updates) — über die Fähigkeiten, die der Adapter meldet.

## Folgen für 1.3.2

Damit 1.3.3 kein Umbau wird, gilt schon in 1.3.2: Jede **Core-Erweiterung** hat getrennt `backend/` und
`frontend/` (wie Module), und Frontend-Code ruft den Server nur über `core/frontend/api/`. Eine
Erweiterung ohne Backend ist erlaubt.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Adapter-Schnittstelle in `core/frontend/api/`; der heutige Code wird Adapter `modulstack` | 2 Tage | ○ |
| Fähigkeiten des Adapters; Oberfläche blendet aus, was fehlt | 1 Tag | ○ |
| Adapter `lokal` (Browser-Speicher, ohne Anmeldung oder OIDC im Browser) | 2 Tage | ○ |
| Frontend ohne Django starten und testen (`npm run dev` ohne Backend, Tests ohne Server) | 1 Tag | ○ |
| Pakete: Frontend als npm-Paket, Backend als Python-Paket — erst, wenn jemand außerhalb sie braucht | 1–2 Tage | ○ |
| Doku: „Eine App nur mit dem Frontend“, „Das Backend ohne unsere Oberfläche“ | ½ Tag | ○ |

**Fertig, wenn** eine App mit `products/starter` und dem Adapter `lokal` ohne Django startet, und
das Backend ohne gebaute Oberfläche alle Tests besteht.

## Docker-Image

**Name: überall WebSuite** (entschieden am 26.10.2026, nach [Namen](../../namen.md)): Image
`websuite`, Compose-Projekt und Dienste `websuite`, `websuite-scheduler`, `websuite-db`, Volumes
`websuite-data`, `websuite-media`, Variablen `WEBSUITE_*`, Pfade `/app` und `/data`. Die Dateien
liegen beim Produkt (`products/websuite/docker/`), nicht im Core; die Namen des Core
(`MODULSTACK_*`) bleiben nur im Inneren des Containers.

Gefragt am 25.10.2026: „Ist es möglich, WebSuite als Docker-Version zu erstellen?“ - **Ja.** Heute
wird direkt auf Debian installiert (`install.sh`, systemd, Caddy, PostgreSQL); in
[1.1](../v1-1/index.md) war Docker Compose schon entschieden, gebaut ist es noch nicht.

Gebaut am 26.10.2026 (vorgezogen) in `products/websuite/docker/` — Anleitung dort im `README.md`.

| Punkt | Aufwand | Status |
|---|---|---|
| Image (`Containerfile`, mehrstufig): Oberfläche und Doku gebaut, Python 3.14 slim, gunicorn und Caddy im Container (wie `Caddyfile.snippet`, SSE ohne Puffer), Benutzer `websuite` (UID 1000), Healthcheck; Zeitpläne als zweiter Dienst desselben Images | 1 Tag | ✅ |
| `compose.yaml`, **bearbeitbar** (deutsch kommentiert): `websuite`, `websuite-scheduler` (`WEBSUITE_SCHEDULER=0` schaltet ab), `websuite-db` (PostgreSQL 17), `websuite-proxy` (Caddy mit HTTPS, Profil `proxy`); alles über `WEBSUITE_*` in `.env`; eigene Ergänzungen in `compose.override.yaml` (Beispiel: Port, externe Datenbank, Traefik); ein Update ersetzt nur das Image | ½ Tag | ✅ |
| Module installieren: der Store merkt sich Pakete in `DATA_DIR/packages`; beim Start spielt der Container sie wieder ein und baut die Oberfläche neu; Neustart über `MODULSTACK_RESTART_FILE`. Dafür im Installer `shutil.move` statt `os.replace` (Papierkorb auf anderem Dateisystem) | 1 Tag | ✅ |
| Updates: neues Image ziehen, Migrationen beim Start | ½ Tag | ✅ |
| Grenzen: Libre-Workspace-Erweiterung (root auf dem Wirt) wird nur angebunden (`WEBSUITE_LW_EXT_URL`/`_KEY`); Apps mit Docker-Installer (Frappe) gehen im Container nicht (kein Docker-Socket); Neubau durch den Store braucht ~3 GB Speicher | – | ✅ dokumentiert |
| Image auf Forgejo veröffentlicht (`forgejo.bit-tag.com/websuite-io/websuite:beta` und `:1.3.1-beta.1`, amd64 und arm64; die Organisation ist privat — Tester brauchen ein Lese-Token für Pakete); dazu `compose.frappe.yaml` für WebSuite mit ERPNext in einem Stack (Image `websuite-io/websuite-frappe:16`), das sich beim Start selbst verbindet. Offen: „Eigene App“ in Libre Workspace mit Unterpfad der compose.yaml prüfen | ½ Tag | 🚧 Images ✅ (26.10.2026) |
| Texte, die im Container nicht passen: Updates („neues Image“ statt „modulstack-update“), MCP-Hinweis (`WEBSUITE_URL`), Anmeldeseite („richtet die Administration ein“), Produktname in MCP, OAuth-Freigabe, Dateinamen der Exporte; eigene 404/403 (JSON unter `/api`, sonst kleine Seite); der Container meldet sich mit `MODULSTACK_CONTAINER` | ½ Tag | ✅ |

Erledigt: 26.10.2026, ausprobiert mit Compose (Anmeldung, Zeitpläne, Neustart und neues Image
behalten Daten und Module, HTTPS über den Proxy). Image 1,98 GB (419 MB komprimiert; davon 959 MB
`node_modules`, die der Store zum Neubau braucht).
