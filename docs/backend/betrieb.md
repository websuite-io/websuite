# Betrieb auf einem Server

modulstack.app auf einem eigenen Debian-Server. Was dafür im Code steht, liegt unter
`core/deploy/linux/`. Wie WebSuite neben Libre Workspace installiert wird, steht bei WebSuite:
[WebSuite installieren](../websuite/installation.md).

## Voraussetzungen

- **Debian 13** (Python 3.13, Caddy und PostgreSQL aus den Paketquellen). Debian 12 reicht
  nicht: Django 6.1 braucht Python 3.12. Prozessor x86_64 oder aarch64.
- **Node** kommt nicht aus Debian, sondern als ein Archiv von nodejs.org (siehe unten).
- Für HTTPS eine Domain, deren DNS auf den Server zeigt — oder `--tls-internal` im eigenen Netz.

## Node

`core/deploy/linux/node.sh` legt Node (Version fest im Skript, zurzeit 24.22.1 LTS) nach
`/usr/local/lib/modulstack-node`; `current` zeigt auf die Version, npm steckt darin. Die Dienste
finden es über ein Drop-in `/etc/systemd/system/modulstack*.service.d/node.conf` (`PATH`) — so baut
auch der Store, wenn er ein Modul installiert. Node braucht der Server deshalb auch mit `--prebuilt`.

- **Warum nicht aus Debian:** Debian zerlegt npm in einige hundert Einzelpakete; auf einem
  beschäftigten Server dauerte der Paketschritt über 20 Minuten. Und Debian 13 bringt Node 20,
  SvelteKit 3 braucht 22.17. Mit dem Archiv dauert Node wenige Sekunden, die ganze Installation
  mit Bau auf dem Server rund eine Minute (geprüft 22.10.2026 auf einem frischen Debian 13).
  Ein schon installiertes Debian-`nodejs` bleibt, falls andere Programme es nutzen.
- **Prüfsumme:** steht in `node.sh`, nicht nur auf nodejs.org — sonst bestätigte der Server, von
  dem das Archiv kommt, sich selbst.
- **root-eigen:** root ruft Node selbst auf; läge es im Baum des Dienst-Benutzers, wäre das eine
  Tür zu root. `update.sh` bindet deshalb die root-eigene Kopie `/usr/local/lib/modulstack/node.sh`
  ein, die `install.sh` anlegt.
- **Neue Node-Version:** `NODE_VERSION` und beide Prüfsummen in `node.sh` ändern (aus
  `SHASUMS256.txt` der Version). Auf dem Server nennt `modulstack-update` dann den Befehl, mit dem
  man die neue `node.sh` übernimmt; das nächste Update holt die Version und entfernt die alte.

## Installieren

```bash
# als root auf dem Server - der Code kommt per git clone
sudo core/deploy/linux/install.sh \
  --source https://forgejo.bit-tag.com/websuite-io/websuite.git --branch main \
  --address websuite.example.org --caddyfile /etc/caddy/Caddyfile
```

| Option | Wofür |
|---|---|
| `--source`, `--branch` | woher der Code kommt (Adresse oder Pfad eines Git-Repositorys) |
| `--address` | Domain (HTTPS über Caddy) oder `:PORT` |
| `--caddyfile` | Block dort eintragen (zwischen `# >>> modulstack` und `# <<< modulstack`), mit `caddy validate` prüfen, Caddy neu laden; passt er nicht, kommt die alte Datei zurück. Ohne: der Block wird nur ausgegeben. Seiten, die Module als `never_embedded` melden, bekommen darin die Rahmen-Regel (`frame-ancestors 'self'`) |
| `--tls-internal` | Zertifikat von Caddy selbst (lokales Netz, etwa `int.de`) |
| `--insecure-http` | ohne HTTPS — nur mit `--address :PORT` im eigenen Netz |
| `--product`, `--api-port` | Produkt unter `products/` (Vorgabe: das einzige dort, heute `websuite`), Port von gunicorn (8150) |
| `--prebuilt DIR` | Oberfläche und Doku nicht bauen, sondern aus `DIR/app` und `DIR/docs` nehmen (für Server mit wenig Speicher, siehe unten) |

Es entsteht:

| Wo | Was |
|---|---|
| `/opt/modulstack` | der Code (git), `.venv`, `build/app` (Oberfläche), `build/docs` (Doku) — gehört dem Benutzer `modulstack`, damit der Installer der App Module einspielen kann |
| `/var/lib/modulstack/data` | Daten: Dateien (`media`), `static` für den Admin, Zeitpläne, Protokolle (`logs/`) |
| `/etc/modulstack/modulstack.env` | Einstellungen (Schlüssel, Datenbank, Adresse) — Zeilen, die man selbst ergänzt (OIDC, SMTP, Libre Workspace), bleiben bei jedem weiteren Aufruf erhalten |
| PostgreSQL | Datenbank und Rolle `modulstack`, Passwort zufällig |
| systemd | `modulstack` (gunicorn auf `127.0.0.1:8150`) und `modulstack-schedules` (die [Zeitpläne](zeitplaene.md)), **gehärtet** (siehe unten) |
| Neustart | nach dem Einspielen eines Moduls schreibt die App `data/restart-request`; `modulstack-restart.path` (root) startet beide Dienste neu — **ohne sudo** |

### Härtung der Dienste

Beide Dienste laufen mit einem Drop-in `/etc/systemd/system/<dienst>.service.d/haertung.conf`, das
`modulstack-update --setup-units` schreibt (Sicherheits-Review vom 22.10.2026):
`NoNewPrivileges` (kein Weg zu mehr Rechten, auch kein `sudo`), `ProtectSystem=strict` mit
Schreibrecht nur in `/opt/modulstack` und `/var/lib/modulstack`, `ProtectHome`, `PrivateTmp`,
`PrivateDevices`, `RestrictSUIDSGID`, Kernel und Uhr geschützt, nur Netz über `AF_UNIX`/`AF_INET*`.
`systemd-analyze security modulstack.service` sinkt damit von 9.2 („UNSAFE“) auf 4.8 („OK“).
Geprüft in einem Debian-Container mit systemd: Schreiben nur in die beiden Ordner, `/etc` und `/usr`
schreibgeschützt, der Stand des Updates lesbar, `sudo` blockiert, Neustart über die Datei.

**Übernehmen auf einem bestehenden Server** (erst die App auf eine Version mit
`MODULSTACK_RESTART_FILE` bringen, dann):

```bash
sudo install -o root -g root -m 755 /opt/modulstack/core/deploy/linux/update.sh /usr/local/sbin/modulstack-update
sudo modulstack-update --setup-units   # Härtung, Neustart-Einheit, alte sudo-Regel weg, Dienste neu
```

Stört die Härtung etwas (eine App, die mehr braucht): `haertung.conf` löschen, `systemctl
daemon-reload`, Dienste neu starten — und den Fall melden.

Beim ersten Aufruf der Adresse führt die [Einrichtung](anmeldung.md#einrichtung-und-lizenz)
durch Sprache, Lizenz und das erste Konto.

## Update-Kanäle

Jeder Server folgt einem Kanal: **Beta** (jede freigegebene Vorabversion `v1.3.0-beta.N`) oder
**Release** (`v1.3.0`). Gewählt wird bei der Installation (`--channel`, `get.sh` nimmt den Kanal
der installierten Version) und danach in der App unter **Einstellungen → Über → Updates**: Kanal,
„nachts automatisch aktualisieren“ (Vorgabe: an bei Beta, aus bei Release) und „Jetzt
aktualisieren“. Plan und Entscheidungen: [Update-Kanäle](../roadmap/v1-3/kanaele.md).

**Edition:** Ohne Schlüssel läuft ein Server als **Community**. Einen Business-Schlüssel gibt man bei der
Installation mit (`--license-key-file DATEI`, oder die Umgebungsvariable `MODULSTACK_LICENSE_KEY`; die Option
`--license-key` steht in der Prozessliste und ist nur zweite Wahl), bei Docker als `WEBSUITE_LICENSE_KEY` in
`.env`, oder später unter **Einstellungen → Über → Edition**. Der Schlüssel liegt in
`/etc/modulstack/modulstack.env` (Modus 640) und wird nie ausgegeben; ein in der App eingetragener geht vor.
Plan: [Editionen](../roadmap/v1-3/editionen.md).

**Freigeben** am Mac, sauberer Stand, `main` gepusht, mit einem Forgejo-Token (repository: Schreiben):

```bash
export MODULSTACK_FORGEJO_TOKEN=<token>
npm run release -- beta              # Probelauf: prüft, testet, baut das Paket
npm run release -- alpha --push      # v<version>-alpha.<n+1>: rein intern, Paket ohne Bundle und Image
npm run release -- beta --push       # v<version>-beta.<n+1>: Paket, Bundle, Image beta - für Testserver
npm run release -- business --push   # die letzte Beta wird v<version>: Bundle, Image latest, Core in der privaten Organisation - für Business
npm run release -- community --push  # v<version> 14 Tage später ins öffentliche Repository, danach der Core allein
npm run release -- core --push       # nur den Core nachholen: Business (privat) und Community (websuite-io)
```

Mit `--security` gilt das Release als **Sicherheitsupdate** (Text „Sicherheitsupdate“ am Release). Daran
entscheidet ein Business-Produktivserver nachts, ob seine Einstellung für Sicherheits- oder für
Funktionsupdates gilt (direkt oder über den Testserver,
[Editionen](../roadmap/v1-3/editionen.md#vom-testserver-in-die-produktion-entschieden-7112026)).

Alpha-Stände gibt es nur, solange die Version in `core/core.json` noch keine Beta hat; sie sind rein intern
und kommen nur aus dem Repository. Betas bekommen Kunden über den Lizenzserver, und nur der Server, der sich
dort mit der Rolle **Test** gemeldet hat ([vier Stränge](../roadmap/v1-3/kanaele.md#vier-stränge-entschieden-7112026)).

**Auf dem Server** führt `modulstack-update --channel` aus, was die App will: neueste Version des
Kanals bestimmen (`core/backend/platform/channels.py`, für root das Programm `modulstack-update-tool`); ist sie nicht neuer als die laufende,
geschieht nichts — ein Wechsel von Beta zu Release **wartet** so, bis Release gleichzieht (die
Datenbank kann nicht zurück). Sonst lädt der Dienst-Benutzer Paket und Prüfsumme aus dem Release,
root sichert die Datenbank nach `/var/backups/modulstack/` (die letzten fünf), Code zum Tag,
tauschen, migrieren, neu starten. Antwortet der Server danach nicht oder passt die Datenbank nicht
(`migrate --check`), kommen Code, Oberfläche und Datenbank aus der Sicherung zurück. Nachts wird
eine gescheiterte Version nicht noch einmal versucht, aus der App schon.

| Was | Wo |
|---|---|
| Wunsch der App (Kanal, automatisch) | `/var/lib/modulstack/data/update.json` |
| Kanal des letzten Updates (Vorgabe ohne Wunsch der App) | `MODULSTACK_UPDATE_CHANNEL` in der Einstellungsdatei – `alpha`, `business` oder `community`; die alten Namen `beta` und `release` gelten weiter |
| Auftrag der App | `/var/lib/modulstack/data/update-request` → `modulstack-update-request.path` |
| nachts | `modulstack-update-auto.timer` (3:30–4:00); wartet, solange `hold` in `update.json` steht (ein Modul lässt die neue Version nicht zu); danach die Module (`store.updates.nightly`, 4:15–5:45) |
| Stand und Protokoll (root, für die App lesbar) | `/var/lib/modulstack-update/status.json`, `update.log` |
| Kanal-Regel, Node und vertraute Schlüssel für root | `/usr/local/lib/modulstack/channels.py`, `node.sh`, `allowed_signers` |
| Programm des Update-Dienstes (Rust): Kanal-Regel, Auftrag der App und Stand lesen und schreiben | `/usr/local/lib/modulstack/modulstack-update-tool` – von `install.sh --prebuilt` aus dem Paket (`native/`); fehlt es oder steht `MODULSTACK_NATIVE=0` in der Einstellungsdatei, nimmt `modulstack-update` Python |
| Module aus dem Store | `/var/lib/modulstack/data/packages/` — nach jedem Core-Update wieder eingespielt, wenn neuer als im Core; dann baut der Server die Oberfläche neu |

Die App darf kein `sudo` (seit 22.10.2026 auch nicht mehr für den Neustart); sie schreibt nur in ihren Datenordner, root liest daraus nur bekannte
Werte. Die Units schreibt `modulstack-update --setup-units` selbst (`install.sh` ruft es auf), nicht
aus dem Baum des Dienstes. `MODULSTACK_PACKAGE_URL` in der Einstellungsdatei ersetzt die Adresse
der Pakete (`<adresse>/<tag>/websuite-prebuilt.tar.gz`), etwa für einen Spiegel.

## Releases signieren

Paket und Code einer Version tragen eine **Signatur des Herstellers** (SSH, Zweck `websuite-release`). So
reicht es nicht, den Server zu übernehmen, auf dem die Pakete liegen: ein fremdes Paket hätte keine
gültige Signatur.

- **Einschalten** (einmal, beim Hersteller): einen Schlüssel anlegen
  (`ssh-keygen -t ed25519 -f ~/.ssh/modulstack-release`) und den öffentlichen Teil in
  `core/keys/allowed_signers` eintragen:
  `release namespaces="modulstack-katalog,websuite-release" ssh-ed25519 AAAA…`. Ab dann signiert
  `npm run release` Paket und Bundle (Schlüssel aus `MODULSTACK_SIGNING_KEY`, Vorgabe
  `~/.ssh/modulstack-release`) und bricht ohne Schlüssel ab, bevor ein Tag gesetzt wird. Jede Signatur
  wird gleich gegen die Liste geprüft. Community übernimmt die Signatur der Beta.
- **Auf dem Server** prüft `modulstack-update` gegen eine **root-eigene Kopie** der Liste
  (`/usr/local/lib/modulstack/allowed_signers`, von `install.sh`). Nennt sie einen Schlüssel für
  `websuite-release`, ist die Signatur Pflicht – geprüft als Dienst-Benutzer und **vor dem Entpacken**;
  fehlt sie oder passt sie nicht, ändert sich nichts. Über den Lizenzserver kommt die Signatur mit
  (`/v1/download`). Ohne Kopie (ältere Installation) wird nicht geprüft; der Hinweis nach dem Update nennt
  den Befehl zum Übernehmen – still übernommen wird sie nie.

## Aktualisieren und entfernen

```bash
sudo modulstack-update --channel  # neueste Version des Kanals (wie „Jetzt aktualisieren“)
sudo modulstack-update            # von Hand: Zweig wie installiert
sudo modulstack-update v1.4.0     # oder ein Tag
sudo core/deploy/linux/uninstall.sh --caddyfile /etc/caddy/Caddyfile            # Daten bleiben
sudo core/deploy/linux/uninstall.sh --caddyfile /etc/caddy/Caddyfile --purge    # alles weg
```

**Warum `modulstack-update` und nicht `/opt/modulstack/…/update.sh`:** Das Update läuft als root,
`/opt/modulstack` gehört aber dem Dienst-Benutzer. Ein Skript dort, das root ausführt, wäre eine Tür
von `modulstack` zu root (Sicherheits-Review 21.10.2026). `install.sh` legt deshalb eine root-eigene
Kopie unter `/usr/local/sbin/modulstack-update` an, und `update.sh` läuft nur aus einer solchen Kopie.
Ändert sich das Skript im Repository, übernimmt es das nicht still, sondern nennt den Befehl dafür.
Ältere Installationen: `install.sh` einmal aus einem eigenen Checkout erneut ausführen (oder `get.sh`).
Fehlen nur `node.sh` oder `channels.py` (Installationen vor dem 22.10.2026), nennt
`modulstack-update` den Befehl, sie zu übernehmen.

`update.sh` spult nur vor (keine Zusammenführung), baut neu, migriert und startet neu. Gebaut wird
daneben (`build/app-next`, `build/docs-next`) und erst danach getauscht; scheitert `npm ci` oder der
Bau, setzen `install.sh` und `update.sh` den Code auf den vorigen Commit zurück, und die alte Fassung
läuft weiter (seit 20.10.2026 - vorher lag dann neuer Code ohne passende Oberfläche da).

**Wenig Speicher:** `npm ci` und der Bau brauchen mehr als 2 GB. Auf einem kleinen Server baut man
Oberfläche und Doku auf einem anderen Rechner mit demselben Stand und übergibt sie mit `--prebuilt`:

```bash
# auf dem Rechner mit genug Speicher, im selben Commit
MODULSTACK_BUILD_DIR=/tmp/ms-build/app npm run build && .venv/bin/mkdocs build -f products/websuite/mkdocs.yml -d /tmp/ms-build/docs
# auf dem Server
sudo core/deploy/linux/install.sh --source … --address … --prebuilt /tmp/ms-build
sudo modulstack-update --prebuilt /tmp/ms-build
```

## Sicherheitsupdates des Systems

PHP, OpenSSL, der Kernel und die übrigen Pakete bekommen ihre Sicherheitsupdates von Debian.
`install.sh` sorgt dafür, dass sie von selbst kommen (`core/deploy/linux/auto-updates.sh`, für sich
aufrufbar):

| Server | Was passiert |
|---|---|
| mit Libre Workspace | nichts doppelt: Libre Workspace spielt jede Nacht `apt-get dist-upgrade` ein (`update_everything.sh`), solange `SYSTEM_AUTOMATIC_UPDATES` nicht `False` ist. `install.sh` meldet, ob das an ist. |
| ohne Libre Workspace | `unattended-upgrades` mit der Vorgabe von Debian (nur Sicherheitsupdates), täglich |
| abgeschaltet | steht in `/etc/apt/apt.conf.d/20auto-upgrades` `Unattended-Upgrade "0"`, bleibt es so; `--no-auto-updates` schaltet nichts ein |

Hinweise an alle Server und Updates aus der WebSuite heraus: [Sicherheitshinweise](../roadmap/v1-3-2/sicherheitshinweise.md).

## E-Mail

Ohne SMTP geht keine Mail hinaus – keine Einladung ins Kunden-Portal, kein „Passwort vergessen“,
keine Nachricht bei einer Antwort. Eingetragen wird es in `/etc/modulstack/modulstack.env`, danach
`systemctl restart modulstack modulstack-schedules`:

| Variable | Beispiel | Wofür |
|---|---|---|
| `MODULSTACK_SMTP_HOST` | `smtp.example.org` | ohne: keine Mail |
| `MODULSTACK_SMTP_PORT` | `587` | Vorgabe 587 |
| `MODULSTACK_SMTP_USER`, `MODULSTACK_SMTP_PASSWORD` | Konto beim Mailanbieter | Anmeldung |
| `MODULSTACK_SMTP_TLS` | `1` | `0` nur für einen Mail-Fänger im eigenen Netz |
| `MODULSTACK_SMTP_FROM` | `support@example.org` | Absender |

**Zum Testen ohne echtes Konto:** ein Mail-Fänger wie Mailpit nimmt jede Mail an und zeigt sie im
Browser, verschickt aber nichts (`docker run -p 1025:1025 -p 8025:8025 axllent/mailpit`, dann
`MODULSTACK_SMTP_HOST` auf den Rechner, `PORT=1025`, `TLS=0`).

## Abrufe ins eigene Netz

Adressen, die ein Benutzer eintippt (Webseiten prüfen, WordPress erkennen), ruft der Server nur
ab, wenn sie ins Internet zeigen – nie `127.0.0.1`, `192.168.…`, `10.…` oder `169.254.169.254`
(Schutz gegen SSRF, `check_public` im ausgehenden Client). Liegen eigene Webseiten im eigenen Netz
oder löst der DNS des Servers (Samba bei Libre Workspace) ihre Namen intern auf, erlaubt
`MODULSTACK_OUTBOUND_ALLOW_PRIVATE=1` in `/etc/modulstack/modulstack.env` solche Ziele wieder.

## Der Schalter `MODULSTACK_ENV=prod`

In `core/backend/config/settings.py`. Ohne ihn bleibt alles wie in der Entwicklung und der Beta.

| Mit `prod` | |
|---|---|
| `DEBUG` | aus (`MODULSTACK_DEBUG=1` schaltet es zur Fehlersuche ein) |
| `/admin` (Djangos technische Verwaltung) | aus — 404; `MODULSTACK_ADMIN=1` in der Einstellungsdatei schaltet es ein, danach `systemctl restart modulstack` |
| Pflicht | `MODULSTACK_SECRET_KEY` (nicht der aus dem Git) und `MODULSTACK_PUBLIC_URL` mit `https://` — sonst bricht der Start mit einem Satz ab, statt später still mit 403 |
| Kekse | `Secure` (ausser mit `MODULSTACK_INSECURE_HTTP=1` und `http://…`) |
| Dateien | `X-Accel-Redirect`: Django prüft Besitz, Caddy liefert die Bytes mit Byte-Ranges (Video spulen, iPhone) — `MODULSTACK_USE_X_ACCEL=0` schaltet es ab |
| Datenbank | PostgreSQL, sobald `MODULSTACK_DB_NAME` gesetzt ist (`…_USER`, `…_PASSWORD`, `…_HOST`, `…_PORT`); sonst SQLite im Datenordner |
| Admin | `collectstatic` nach `MODULSTACK_STATIC_ROOT` (Vorgabe `DATA_DIR/static`) |

## Neben Libre Workspace

Wie WebSuite neben Libre Workspace installiert wird (`get.sh`, `setup-modulstack`, Anmeldung über
Libre Workspace, Erweiterung), steht bei WebSuite: [WebSuite installieren](../websuite/installation.md).
Der Core selbst braucht dafür nichts Besonderes – `install.sh` wie oben.

## Sicherung

**Neben Libre Workspace** sichert dessen Borg-Sicherung jede Nacht den ganzen Server. Sie hält
Mail, Docker, PHP und MariaDB an, **PostgreSQL aber nicht** – eine Kopie der laufenden
Datenbankdateien wäre nicht verlässlich. Deshalb trägt `setup-modulstack` einen Abschnitt in
`/var/lib/libre-workspace/portal/stop_additional_services.sh` ein (zwischen `# >>> WebSuite` und
`# <<< WebSuite`, bei jedem Aufruf ersetzt): vor jeder Sicherung ein Dump nach
`/var/backups/websuite/modulstack.pgdump` (nur root). Die WebSuite läuft dabei weiter. Die Dateien
der WebSuite (`/var/lib/modulstack/data`, Anhänge, Aufnahmen) nimmt Borg ohnehin mit.

**Zurückspielen** aus einer Sicherung (Datei aus dem eingehängten Borg-Archiv holen):

```bash
systemctl stop modulstack modulstack-schedules
sudo -u postgres dropdb modulstack && sudo -u postgres createdb -O modulstack modulstack
pg_restore -d modulstack -U modulstack -h localhost --no-owner /pfad/zu/modulstack.pgdump
#   (Passwort: MODULSTACK_DB_PASSWORD in /etc/modulstack/modulstack.env)
systemctl start modulstack modulstack-schedules
```

Daneben gibt es die Sicherung in der App (Einstellungen → Daten): ein Konto als ZIP.

**Durchsuchen und zurückholen** geht unter Server → Verwaltung → Backups (nur Administratoren,
mit erneuter Anmeldung) – siehe [Sicherungen in der WebSuite](../module/libreworkspace/roadmap/v0-4/sicherungen.md).
Eine dafür eingehängte Sicherung hängt der Timer `libreworkspace-modulstack-backups-cleanup` nach
zehn Minuten wieder aus, und vor jeder nächtlichen Sicherung der Abschnitt der WebSuite.

## Geprüft

- Alle Migrationen und die ganze Testsuite gegen PostgreSQL 17 (Docker), siehe
  [Core 1.3](../roadmap/v1-3/index.md#betrieb-neben-libre-workspace).
- Der Caddy-Block mit `caddy validate` (Caddy 2.11), einschliesslich `handle_response` für X-Accel.
- Die Installation in einer frischen Debian-13-VM (OrbStack): Anmelden, Schreiben, sichere Kekse,
  Admin, Abspielen mit Byte-Ranges (206), Update mit `update.sh`.
- `setup-modulstack` auf einer Kopie eines Libre-Workspace-Servers (Debian 13, Portal nur mit
  IP): WebSuite auf `:23817`, Knopf „Mit Libre Workspace anmelden“, OIDC-Anbieter erreichbar,
  Portal von Libre Workspace unverändert. Eine echte Anmeldung über OIDC steht noch aus.
- Gefunden dabei: der PostgreSQL-Cluster lief nach der Paketinstallation nicht (jetzt
  ausdrücklich gestartet); ohne Hostnamen braucht Caddy die IP in der Adresse.
