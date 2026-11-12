# Befehle auf einen Blick

Alles, was man im Alltag tippt – aus dem Projektordner heraus. Die Hintergründe stehen auf den
verlinkten Seiten; hier nur, was man kopiert.

## Einrichten (einmalig)

```bash
npm install
python3 -m venv .venv
.venv/bin/pip install -r core/backend/requirements.txt       # Backend und Doku (mit Hashes)
.venv/bin/pip install -r core/backend/requirements-dev.txt   # pytest, pip-tools - nur zum Entwickeln
npm run pip:lock   # nach einer Aenderung an requirements.in: Fassungen und Hashes neu erzeugen
```

## Starten

| Was | Befehl | Adresse |
|---|---|---|
| **Die App** (Django + Vite, Migrationen vorweg) | `./dev.sh` | <http://localhost:5173> |
| **Die Doku** (Vorschau, lädt bei jeder Änderung neu) | `npm run docs` | <http://127.0.0.1:8001> |

`Strg+C` beendet beides. `./dev.sh` bricht ab, wenn 8000 oder 5173 schon belegt sind – dann
läuft noch ein Server (`lsof -iTCP:8000 -sTCP:LISTEN -P -n`).

Ports: **5173** App · **8000** Django · **8001** Doku.

## Prüfen – vor jedem Commit

| Was | Befehl |
|---|---|
| Typen, Svelte und Schichtregeln | `npm run check` |
| Frontend-Tests (Vitest) | `npm test` |
| Backend-Tests (pytest, mit Schichtprüfung) | `.venv/bin/pytest` |
| Doku bauen – muss ohne Warnung durchlaufen | `npm run docs:build` |
| Farben nur aus Tokens | `npm run audit:palette` |

**Vor einem Release auch gegen PostgreSQL und einen echten Mailserver** (braucht Docker) — der
Server nutzt PostgreSQL, die Tests sonst SQLite, und SQLite prüft zum Beispiel die Länge von
Textfeldern nicht:

| Was | Befehl |
|---|---|
| `migrate` von leer, Upgrade von der letzten Beta, voller pytest-Lauf auf PostgreSQL | `npm run test:postgres` |
| Mail → Ticket → Antwort → Mail gegen GreenMail (IMAP und SMTP über TLS) | `npm run test:mail` |

Einzelheiten: [Tests mit PostgreSQL und Mail](backend/entwicklung.md#tests-mit-postgresql-und-mail).

## Neues Modul oder neue Erweiterung

| Was | Befehl |
|---|---|
| Gerüst für ein Modul | `npm run neu -- modul <name> [--label "…"] [--produkt websuite]` |
| Gerüst für eine Erweiterung | `npm run neu -- erweiterung <modul>.<name> [--platz <platz>]` |

Danach `makemigrations`, `migrate`, `npm run check`, Tests — [Eine eigene App](konzept/eigene-app.md).

## Datenbank und Daten

Alle über `.venv/bin/python core/backend/manage.py …`:

| Was | Befehl |
|---|---|
| Migrationen anwenden | `migrate` |
| Migration nach Modelländerung | `makemigrations <app>` – `core`, `scripts` oder `crm` |
| Konto anlegen | `createsuperuser` |
| Sicherung einlesen | `import_backup <datei> --user <name>` (`--dry-run` probt, `--replace` ersetzt) |
| CRM-Beispieldaten | `crm_demo --user <name>` |
| Demo-Skripte (Telefon und Video) | `scripts_demo --user <name>` |
| Zeitpläne der Module ausführen | `run_schedules` (einmal), `--loop` (als Dienst), `--only <name>` — [Zeitpläne](backend/zeitplaene.md) |
| CRM aus NocoDB übernehmen | `crm_nocodb_import --user <name> [--unternehmen <Kurzzeichen>]` (`--dry-run` probt; Zugang aus der `.env`; ohne `--unternehmen` das erste Unternehmen) |
| Nummern einmal auf das ID-Schema umstellen | erst `crm_nummern_umstellen`, dann `projekte_nummern_umstellen` (je `--probe` zum Ansehen; ein zweiter Lauf bricht ab, `--erneut` erzwingt) — [Nummern](module/crm/roadmap/v0-7/nummern.md) |
| Produkte, Projekte, Leistungen, Tickets aus NocoDB übernehmen | `leistungen_nocodb_import --nur produkte`, `projekte_nocodb_import`, `leistungen_nocodb_import`, `tickets_nocodb_import` (je `--probe`; liest den Spiegel von `crm_nocodb_import`) |
| Verwaiste Dateien finden | `cleanup_media` (löscht erst mit `--delete`) |
| Django-Shell | `shell` |

Auf dem Server laufen diese Befehle **als Dienst-Benutzer**, nie als root — sonst gehören
Merkerdateien und neue Dateien im Datenordner root, und der Dienst kann sie nicht mehr schreiben.

Probelauf gegen eine **Kopie** der Daten statt gegen die echte Datenbank:

```bash
cp -r core/data /tmp/probe
MODULSTACK_DATA_DIR=/tmp/probe .venv/bin/python core/backend/manage.py runserver 8000
```

## Skizzen

Eine `.drawio.svg` wird nie von Hand geändert, sondern aus ihrer Beschreibung erzeugt
(siehe [Diese Doku](doku.md)):

```bash
python3 docs/<bereich>/diagrams/quelle/<name>.py            # erzeugt ../<name>.drawio.svg
core/tools/vorschau.sh docs/<bereich>/diagrams/<name>.drawio.svg   # Vorschau als PNG
```

## Umgebungsvariablen

| Variable | Vorgabe | Wofür |
|---|---|---|
| `MODULSTACK_DATA_DIR` | `core/data/` | Wo `db.sqlite3`, `media/`, `modules.json`, Aufträge und Papierkorb liegen |
| `MODULSTACK_PRODUCT` | das einzige unter `products/` (`websuite`) | Welches `products/<name>/product.json` das Backend lädt |
| `VITE_MODULSTACK_PRODUCT` | wie oben | Dasselbe fürs Frontend |
| `MODULSTACK_PUBLIC_URL` | leer | Öffentliche HTTPS-Adresse (Tunnel, Server) – nötig für claude.ai, siehe [Schnittstellen](backend/schnittstellen.md) |
| `MODULSTACK_BUILD_CMD` | `npm run build` | Womit der Installer baut; leer: nicht bauen – siehe [Module verwalten](backend/module-verwalten.md) |
| `MODULSTACK_RESTART_FILE` | leer | Auf dem Server: Datei, die der Installer schreibt, damit `modulstack-restart.path` neu startet (ohne sudo) |
| `MODULSTACK_RESTART_CMD` | leer | Sonst: wie der Installer den Server neu startet; beides leer: `settings.py` anfassen (`runserver` lädt neu) |

## Bauen für den Betrieb

```bash
npm run build              # Frontend nach build/app
npm run pack -- <modul>    # Modul als Paket nach dist/<modul>-<version>.zip
npm run module:package -- <ordner>                    # Community-Paket: ZIP, SHA-256, Inhaltsprüfsumme
npm run module:package -- <ordner> --sign             # dazu .websuite/paket.sig für eine Git-Quelle
npm run module:package -- <ordner> --katalog <pfad>   # Version in eine katalog.json eintragen
```

Module der WebSuite reisen mit ihrem Release (`npm run release`), einzeln veröffentlicht wird nichts
mehr ([Module veröffentlichen](backend/module-verwalten.md#module-veröffentlichen)); `module:package`
ist für Kunden- und Community-Module ([Community-Pakete bauen](backend/module-verwalten.md#community-pakete-bauen)).

Installiert wird ein Paket unter Einstellungen → Module –
[Module verwalten](backend/module-verwalten.md).

Mehr: [Entwicklung Frontend](frontend/entwicklung.md) · [Entwicklung Backend](backend/entwicklung.md)
