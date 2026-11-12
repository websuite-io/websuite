# Entwicklung

```bash
python3 -m venv .venv && .venv/bin/pip install -r core/backend/requirements.txt -r core/backend/requirements-dev.txt   # einmalig
./dev.sh                                   # Django auf 8000, Vite auf 5173, Migrationen vorweg
.venv/bin/pytest                           # 11 pytest-Dateien, von der Repo-Wurzel aus
.venv/bin/python core/backend/manage.py …  # jedes andere Kommando
```

Was `dev.sh` vorher prüft, steht in der [Entwicklung des Frontends](../frontend/entwicklung.md).

`manage.py` liegt in `core/backend/` und setzt die Repo-Wurzel auf den Suchpfad, damit
`core` und `modules` als Pakete importierbar sind. Es nimmt dabei seinen eigenen Ordner
**aus** dem Suchpfad: sonst verdeckte `core/backend/platform/` das Modul `platform` der
Standardbibliothek, und Django fiele schon beim Start um. `pytest.ini` liegt an der Wurzel.

## Daten und Produkt

| Variable | Vorgabe | Wofür |
|---|---|---|
| `MODULSTACK_DATA_DIR` | `core/data/` | Wo `db.sqlite3` und `media/` liegen — für den Server, oder für einen Probelauf gegen eine Kopie |
| `MODULSTACK_PRODUCT` | das einzige unter `products/` (`websuite`; der frühere Name `modulstack_app` gilt weiter) | Welches `products/<name>/product.json` gilt |

## Was geprüft ist

Hinten liegt der Schwerpunkt auf dem, was sonst unbemerkt bricht: Eigentum
(parametrisiert über jedes Modell), Medien, Sicherungs-Rundlauf, Manifest,
Registry, die Aktivierung aus `product.json` und die Schichtregeln
(`core/backend/registry/test_layers.py`): der Core importiert nie aus `modules`.
Anmeldung, Passwort und Einstellungen sind ohne ein einziges Modul geprüft.

## Tests mit PostgreSQL und Mail

`.venv/bin/pytest` läuft auf SQLite und ohne Netz. Zwei Läufe mit Docker (OrbStack oder Docker
Desktop) prüfen, was SQLite und nachgebaute Server nicht zeigen — vor jedem Release und nach
Änderungen an Migrationen oder am Mail-Weg:

| Was | Befehl |
|---|---|
| Alles auf PostgreSQL: `migrate` von leer, Upgrade von der letzten Beta, voller pytest-Lauf | `npm run test:postgres` |
| Nur einzelne Schritte | `bash core/tools/pg-test.sh leer upgrade` (Schritte `leer`, `upgrade`, `pytest`) |
| Upgrade von einer bestimmten Fassung | `bash core/tools/pg-test.sh upgrade --von v1.3.1-beta.2` |
| pytest auf PostgreSQL, nur ein Teil | `bash core/tools/pg-test.sh pytest -- modules/tickets -x` |
| Mail Ende zu Ende gegen einen echten Mailserver | `npm run test:mail` |

**PostgreSQL** (`core/tools/pg-test.sh`): startet einen Wegwerf-Container `postgres:17`, nur an
`127.0.0.1` auf einem freien Port, mit zufälligem Passwort, und setzt `MODULSTACK_DB_*` (wie im
[Betrieb](betrieb.md)). Je Schritt eine frische Datenbank und ein eigener Datenordner. **Upgrade:**
der Stand des neuesten Tags `v*-beta.*` (oder `--von`) in einem temporären `git worktree` —
`migrate`, Demo-Daten (`crm_demo`, `scripts_demo`, `kundenportal_demo`, damit Datenmigrationen
Zeilen sehen), danach `migrate` im aktuellen Baum. Container und worktree werden am Ende entfernt,
auch bei Fehlern.

**Mail** (`modules/tickets/extensions/mail/backend/test_mailserver.py`, Marker `mailserver`, nur
mit `--mailserver`): startet GreenMail (`greenmail/standalone`, SMTP und IMAP in einem Container —
Mailpit kann kein IMAP) mit einem Zertifikat für `localhost`, das der Test erzeugt. Der Weg ist
echt: Kunde schreibt per SMTP → Abruf per IMAP über TLS → Ticket an seiner Organisation →
öffentliche Antwort im Ticket → Mail beim Kunden mit „[Ticket …]“ im Betreff und `In-Reply-To` →
Antwort des Kunden im selben Ticket; ein Fremder mit der Nummer im Betreff bekommt ein eigenes
Ticket. Dem Zertifikat vertraut der Test über `SSL_CERT_FILE`, wie einer eigenen
Zertifizierungsstelle im Betrieb — der Produktcode prüft Zertifikat und Namen wie immer, ein
zweiter Test zeigt, dass ein fremdes Zertifikat abgelehnt wird.

## Browser-Tests

Was Vitest ohne Browser nicht sieht — Fokus, Tastenkürzel, Neuladen, Ziehen —, prüft ein eigener,
**optionaler** Lauf in Chromium. Er gehört nicht zu `npm run check` (braucht Chromium, etwa eine
Minute) und gehört vor ein Release eines Moduls, das Tests hat, und nach Änderungen an dem, was sie
prüfen.

| Was | Befehl |
|---|---|
| Alle Browser-Tests | `npm run test:browser` |
| Nur ein Modul (oder `core`) | `npm run test:browser -- --nur desktop` |
| Im sichtbaren Fenster, Datenordner behalten | `npm run test:browser -- --sichtbar --behalten` |

**Ablauf** (`core/tools/browser-test.mjs`): ein Wegwerf-Datenordner (`MODULSTACK_DATA_DIR` im
temporären Verzeichnis) mit frischer Datenbank (`migrate`), ein Administrator `browser-test`, die
Lizenz bestätigt; dann Django und Vite auf **eigenen Ports** (8093 und 5193, über
`BROWSER_TEST_API_PORT`/`BROWSER_TEST_PORT` änderbar) mit eigenem Zwischenspeicher von Vite
(`MODULSTACK_VITE_CACHE`) — ein laufendes `npm start` auf 8000/5173 bleibt unberührt. Jeder Test
bekommt einen frischen Browser-Kontext mit angemeldetem Konto. Am Ende gehen beide Server (ganze
Prozessgruppe) und der Datenordner; scheitert ein Test, bleibt der Ordner mit einem Bildschirmfoto.
Chromium ist der von Playwright (`npx playwright-core install chromium-headless-shell`) oder
`BROWSER_TEST_CHROMIUM`.

**Tests schreiben:** beim Code, den sie prüfen — `modules/<modul>/frontend/**/*.browser.mjs`
(im Core `core/frontend/**/*.browser.mjs`). Die Datei exportiert `tests = [{ name, run }]`;
`run({ page, context, base, api, step })` bekommt die Seite (playwright-core), `api(method, pfad,
rumpf)` für Aufrufe als das angemeldete Konto (mit CSRF) und `step(text)` für die Meldung beim
Scheitern. Geprüft wird mit `node:assert`. Ein Test räumt selbst auf, was er braucht — die
Datenbank gilt für den ganzen Lauf. Beispiel: `modules/desktop/frontend/browser/desktop.browser.mjs`
(Fenster öffnen, andocken per Kürzel, neu laden, Escape gibt den Fokus zurück, Fensterliste ab
5 Fenstern, Hinweis bei verbotenem Einbetten).

## Ausliefern

In der Auslieferung liegen die statischen Dateien aus `build/app/` und `/api` hinter
demselben Ursprung; dafür ist Caddy vorgesehen
([Betrieb, Roadmap 1.1](../roadmap/v1-1/betrieb.md)) — gebaut ist das noch nicht.
