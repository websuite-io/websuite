# WebSuite mit Docker

WebSuite als Container: Oberfläche und API (`websuite`), die Zeitpläne (`websuite-scheduler`),
PostgreSQL (`websuite-db`) und auf Wunsch ein Caddy mit automatischem HTTPS (`websuite-proxy`).
Alles Einstellbare steht in `compose.yaml` und `.env` – das Image muss dafür nie neu gebaut werden.

| Datei | Wofür |
|---|---|
| `compose.yaml` | die Dienste, kommentiert; darf bearbeitet werden |
| `.env.example` | alle Einstellungen (`WEBSUITE_*`) mit Erklärung – Vorlage für `.env` |
| `compose.override.example.yaml` | Beispiele für eigene Ergänzungen – Vorlage für `compose.override.yaml` |
| `compose.build.yaml` | das Image selbst bauen statt laden |
| `compose.frappe.yaml` | Frappe mit ERPNext, HRMS, Helpdesk, CRM und Insights dazu (siehe „Mit ERPNext“) |
| `Containerfile`, `entrypoint.sh`, `Caddyfile` | das Image |

## Start in 5 Schritten

1. **Docker** mit Compose installieren (Docker Engine 24 oder neuer, `docker compose version`).
2. **Dateien holen:** `compose.yaml` und `.env.example` in einen Ordner, etwa `/srv/websuite`.
3. **Einstellen:** `cp .env.example .env`, dann in `.env` mindestens `WEBSUITE_DB_PASSWORD`
   setzen (`openssl rand -hex 24`). Mit eigener Domain und HTTPS: `WEBSUITE_DOMAIN=websuite.example.org`
   und `COMPOSE_PROFILES=proxy` (Ports 80 und 443 müssen frei sein und die Domain auf den Server
   zeigen). Ohne Domain ist WebSuite unter `http://localhost:8090` erreichbar.
4. **Starten:** `docker compose up -d` – beim ersten Start legt WebSuite die Datenbank an
   (`docker compose logs -f websuite` zeigt, wann es „bereit“ ist).
5. **Erstes Konto anlegen:**
   `docker compose exec websuite /app/products/websuite/docker/entrypoint.sh manage createsuperuser`
   – dann im Browser anmelden.

## Einstellen und erweitern

- **Einstellungen** in `.env` ändern, dann `docker compose up -d` – die Container starten neu, das
  Image und die Daten bleiben.
- **Eigene Ergänzungen** (anderer Port, zusätzliche Volumes, Labels für Traefik, eigene Datenbank)
  gehören in `compose.override.yaml` – Vorlage `compose.override.example.yaml`. Compose liest sie
  automatisch dazu; `docker compose config` zeigt das Ergebnis.
- **Ohne eigenen Proxy** (Libre Workspace, Traefik, Caddy oder nginx steht davor): `COMPOSE_PROFILES`
  leer lassen; der Proxy leitet auf `127.0.0.1:8090` (`WEBSUITE_PORT`) und setzt
  `X-Forwarded-Proto`. In `.env` `WEBSUITE_DOMAIN` (oder `WEBSUITE_URL`) auf die Adresse setzen,
  unter der WebSuite von außen erreichbar ist – sonst scheitern Anmeldung und Speichern.
- **Zeitpläne abschalten:** `WEBSUITE_SCHEDULER=0`.
- **Speicher und Prozessoren:** `WEBSUITE_MEMORY`, `WEBSUITE_CPUS` u. a. in `.env`.

## Mit ERPNext

`compose.frappe.yaml` legt eine Frappe-Instanz mit **ERPNext, HRMS, Helpdesk, Frappe CRM und
Insights** (Frappe 16, Image aus `modulstack-frappe`) ins selbe Compose-Projekt. WebSuite verbindet
sich von selbst – kein API-Schlüssel zum Abtippen.

```
docker compose -f compose.yaml -f compose.frappe.yaml up -d
docker compose -f compose.yaml -f compose.frappe.yaml logs -f frappe-create-site
```

Oder einmal in `.env`: `COMPOSE_FILE=compose.yaml:compose.frappe.yaml` – dann reicht `docker compose up -d`.

1. **In `.env`** (Vorlage `.env.example`, Abschnitt „Mit ERPNext“): `FRAPPE_DB_PASSWORD`,
   `FRAPPE_COMPANY` und, wenn gewünscht, `FRAPPE_CHART_OF_ACCOUNTS` (`SKR03 mit Kontonummern`
   oder `SKR04 mit Kontonummern`). Mit eigener Domain: `FRAPPE_DOMAIN=erp.example.org` – mit
   `COMPOSE_PROFILES=proxy` holt Caddy dann Zertifikate für beide Namen.
2. **Erster Start** (10–20 Minuten): `frappe-create-site` legt die Site an, installiert
   `FRAPPE_APPS`, schließt die Einrichtung ohne Assistent ab (Firma, Kontenrahmen, Geschäftsjahr,
   Deutsch, Euro) und legt den Dienstbenutzer `FRAPPE_SERVICE_USER` mit API-Schlüssel an. Der
   Schlüssel liegt im Volume `frappe-keys`; WebSuite liest ihn (nur lesend) und legt die
   Verbindung `frappe` an – intern über `http://frappe-frontend:8080`, im Browser über
   `FRAPPE_DOMAIN` bzw. `http://localhost:8095`. Das Passwort des Administrators steht im
   Protokoll von `frappe-create-site` (oder vorher `FRAPPE_ADMIN_PASSWORD` setzen).
3. **In WebSuite:** Einstellungen → Module → Frappe zeigt die Instanz und ihre Apps; die
   Buchhaltung nimmt diese Verbindung ohne weitere Wahl. Unter Buchhaltung → Organisation einem
   Kunden in ERPNext zuordnen – dann stehen Rechnungen an der Organisation und im Kunden-Portal.

Jeder weitere Start ändert nichts: fehlende Apps aus `FRAPPE_APPS` werden nachinstalliert, die
Einrichtung und der Schlüssel bleiben. Einen neuen Schlüssel gibt es, wenn man
`websuite.json` im Volume `frappe-keys` löscht und `frappe-create-site` erneut startet
(`docker compose … up -d frappe-create-site`, danach `websuite` neu starten).

Zur Sicherung gehören dann auch `websuite_frappe-db` und `websuite_frappe-sites`.

## Update

```
docker compose pull
docker compose up -d
```

Das neue Image migriert die Datenbank beim Start. Die Module der WebSuite kommen **nur mit dem
Image** — jedes Update bringt sie alle in der Version des Release. Community-Module (aus einer
Quelle des Store oder hochgeladen) liegen im Volume `websuite-data` (`/data/packages`) und werden
beim Start wieder eingespielt; dann baut WebSuite die Oberfläche einmal neu (ein paar Minuten,
braucht `WEBSUITE_MEMORY` von mindestens 3g). Ein früher aus dem Katalog geladenes Paket eines
Moduls der WebSuite legt der Start in `/data/trash` — das Image gewinnt.

Ein Update ersetzt nur das Image. `compose.yaml`, `compose.override.yaml` und `.env` sind
Dateien auf dem Server und bleiben, wie sie sind. Kommt mit einer neuen Version eine neue
`compose.yaml`, ersetzt man nur sie – eigene Änderungen stehen deshalb besser in
`compose.override.yaml` und `.env`. Für eine feste Version statt der neuesten:
`WEBSUITE_IMAGE=…/websuite:0.8.0`.

In der App unter Einstellungen → Updates gibt es im Container kein Update – es ist das neue Image.
Automatisch, mit Sicherung vorher und Rückweg: `websuite-host` (nächster Abschnitt).

## Auf dem eigenen Server: `websuite-host`

Was der Container selbst nicht kann (er hat keinen Zugriff auf Docker), erledigt
`host/websuite-host` auf dem Server, als root:

```bash
curl -fsSL -H "Authorization: token $WEBSUITE_TOKEN" -o /tmp/websuite-host \
  https://forgejo.bit-tag.com/api/v1/repos/websuite-io/websuite/raw/products/websuite/docker/host/websuite-host
bash /tmp/websuite-host setup --dir /srv/websuite      # einmal; danach liegt es unter /usr/local/sbin
```

**Mehrere Installationen** (etwa produktiv und Demo): je Installation ein eigener Ordner mit eigener
`.env` – darin `COMPOSE_PROJECT_NAME=websuite-demo` (eigene Container, Volumes, Datenbank) und ein
eigener `WEBSUITE_PORT` –, dann `websuite-host setup --dir /srv/websuite-demo`. Ohne `--dir` gelten
`backup`, `update` und `status` für alle; Sicherungen liegen je Projekt unter
`/var/backups/websuite/<projekt>`.

| Befehl | Was |
|---|---|
| `websuite-host setup [--no-auto]` | nachts um 03:30 Update (Timer `websuite-update.timer`), Sicherung vor jeder Sicherung von Libre Workspace, Erweiterung von Libre Workspace für den Container freigeben |
| `websuite-host backup` | Datenbank (`pg_dump`), Volumes `websuite-data` und `websuite-media`, `.env` und `compose.yaml` nach `/var/backups/websuite` |
| `websuite-host update` | Sicherung, neues Image, warten bis „healthy“ – sonst altes Image und Datenbank aus der Sicherung zurück |
| `websuite-host ext-install <archiv>` | Erweiterung von Libre Workspace einspielen oder erneuern (Archiv des Repositorys: `…/api/v1/repos/websuite-io/websuite/archive/main.tar.gz`), danach für den Container freigeben |
| `websuite-host status` | Container, Image, letzte Sicherung, nächster Lauf |
| `websuite-host cockpit --adresse <https://…>` | Cockpit und PCP, nur auf 127.0.0.1, Block für Caddy (unten) |
| `websuite-host protokoll [--tage 90]` | Anmeldungen, Befehle (auditd) und sudo-Sitzungen aufzeichnen (unten) |
| `websuite-host protokoll --weiterleiten <host:port> --ca … --cert … --key …` | Protokolle per TLS an einen anderen Server, Puffer auf der Platte; `--aus` schaltet ab (unten) |


## Demo-Instanz neben der produktiven

Zum Vorführen läuft eine zweite, getrennte Installation (Modul [Demo](../../../docs/module/demo/index.md)):

1. Eigener Ordner mit `compose.yaml` und `.env`, etwa `/srv/websuite-demo`.
2. In der `.env` der Demo: `COMPOSE_PROJECT_NAME=websuite-demo` (eigene Container, Volumes, Datenbank),
   `WEBSUITE_PORT=8191`, `WEBSUITE_DEMO=1`, eine eigene Domain (`WEBSUITE_DOMAIN=demo.example.com`),
   eigene `WEBSUITE_DB_PASSWORD` und `WEBSUITE_SECRET_KEY`. Optional `WEBSUITE_DEMO_PASSWORD` (ein
   gemeinsames Passwort; sonst zufällig).
3. `docker compose up -d`, dann ein eigenes Konto für den Betreiber anlegen:
   `docker compose exec websuite /app/products/websuite/docker/entrypoint.sh manage createsuperuser`.
   Damit anmelden, **Demo → Demo-Daten erzeugen**; **Einstellungen**: nachts zurücksetzen und Zugänge auf
   der Anmeldeseite (dort erscheinen nur Team und Kunden-Portal, nie der Demo-Admin).
4. `websuite-host setup --dir /srv/websuite-demo` für Update und Sicherung — **ohne** die Erweiterung
   von Libre Workspace (die gehört der produktiven Installation).

Nur mit `WEBSUITE_DEMO=1` legt das Modul etwas an oder löscht es; auf der produktiven bleibt die
Variable leer. Mails und Abrufe nach außen sind auf der Demo gesperrt (`WEBSUITE_DEMO_MAIL=1`,
`WEBSUITE_DEMO_OUTBOUND=1` erlauben sie).

Auf der Demo ist jedes Konto außer einem Superuser ein Demo-Konto. Demo-Konten sehen alles, schreiben
aber nur in den Daten der Module — keine API-Schlüssel, Verbindungen, Webhooks, Links, Gruppen oder
Konten, keine Module, kein Store, keine Updates, keine Einstellungen der Unternehmen, kein
Zurückspielen einer Sicherung, kein neues Passwort, nicht `/admin`. Das Zurücksetzen räumt auch auf,
was Besucher an der Plattform und an Dateien hinterlassen. Auf der Demo keine echten Zugangsdaten
hinterlegen.

## Sicherung

Alles, was zählt, liegt in drei Volumes:

| Volume | Inhalt |
|---|---|
| `websuite_websuite-db` | die Datenbank |
| `websuite_websuite-data` | Einstellungen, Module aus dem Store, Schlüssel (`/data/secret`) |
| `websuite_websuite-media` | hochgeladene Dateien und Aufnahmen |

Die Datenbank im laufenden Betrieb sichern:

```
docker compose exec websuite-db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' > websuite-db.dump
```

Die beiden anderen Volumes als Archiv:

```
docker run --rm -v websuite_websuite-data:/v/data:ro -v websuite_websuite-media:/v/media:ro \
  -v "$PWD":/sicherung alpine tar czf /sicherung/websuite-dateien.tar.gz -C /v .
```

Dazu `.env` sichern – darin steht das Passwort der Datenbank. Zurück: Volumes leer anlegen,
Archiv auspacken, `pg_restore -U websuite -d websuite --clean` mit der Sicherung der Datenbank.

## Libre Workspace: „Eigene App“

WebSuite läuft neben Libre Workspace als eigene App; Libre Workspace stellt die Subdomain und
das Zertifikat, WebSuite braucht keinen eigenen Proxy.

1. In Libre Workspace unter Server → Apps → **Eigene App**, Quelle **Git**: dieses Repository,
   Datei `products/websuite/docker/compose.yaml` – oder Quelle **Compose** und den Inhalt von
   `compose.yaml` einfügen.
2. Subdomain wählen, etwa `websuite`, Port `8090` (wie `WEBSUITE_PORT`).
3. Unter `.env` der App mindestens setzen:
   `WEBSUITE_DB_PASSWORD=…` und `WEBSUITE_DOMAIN=websuite.<ihre-domain>` (`COMPOSE_PROFILES` leer).
4. Für die Anmeldung über Libre Workspace in dessen Portal einen OIDC-Client anlegen und
   `WEBSUITE_OIDC_ISSUER` (`https://portal.<ihre-domain>/openid`), `WEBSUITE_OIDC_CLIENT_ID` und
   `WEBSUITE_OIDC_CLIENT_SECRET` eintragen.
5. „Neu bauen“ bzw. starten; das erste Konto wie oben in Schritt 5 anlegen.

Das Image wird geladen, nicht gebaut – ein Bau braucht mehr Speicher, als ein Server neben Libre
Workspace meist frei hat.

## Erweiterung für Libre Workspace (Server, Gesundheit)

Läuft WebSuite im Container auf dem Server von Libre Workspace, hört die Erweiterung zusätzlich auf
der Docker-Brücke — erreichbar nur für Container auf diesem Server, nicht aus dem Netz; jeder Aufruf
braucht ihren Schlüssel. Als root auf dem Server (die Erweiterung ist mit `setup-modulstack` oder von
Hand eingerichtet, siehe `modules/libreworkspace/server/README.md`):

```bash
ip -4 addr show docker0 | grep inet          # Adresse der Brücke, meist 172.17.0.1
mkdir -p /etc/systemd/system/libreworkspace-modulstack-ext.service.d
printf '[Service]\nEnvironment=MODULSTACK_EXT_BIND_DOCKER=172.17.0.1\n' \
  > /etc/systemd/system/libreworkspace-modulstack-ext.service.d/docker.conf
systemctl daemon-reload && systemctl restart libreworkspace-modulstack-ext
/usr/lib/libre-workspace-modulstack/bin/libreworkspace-modulstack-key   # neuer Schlüssel, ersetzt den alten
```

In `.env`: `WEBSUITE_LW_EXT_URL=http://host.docker.internal:11124`, `WEBSUITE_LW_EXT_KEY=<schlüssel>`,
`WEBSUITE_LW_PORTAL_URL=https://portal.<ihre-domain>`, dann `docker compose up -d`. Den Namen
`host.docker.internal` setzt `compose.yaml` (`extra_hosts`).

## Cockpit und Terminal

Ein Terminal auf dem Server, dazu Logs, Dienste und Platten: **Cockpit** (Debian-Paket, Anmeldung
mit den Linux-Konten des Servers). Die WebSuite springt nur dorthin — sie speichert **keine
Zugangsdaten** für Cockpit und bettet es nicht ein (Cockpit erlaubt Rahmen nur vom selben Ursprung;
unter der Adresse der WebSuite reichte ein Fehler in einem der beiden bis zur Root-Shell). Netzwerk,
Benutzer und Container bleiben bei Libre Workspace, VMs bei Proxmox.

**1. Einrichten** (als root auf dem Server; wiederholbar, geänderte Dateien werden vorher gesichert):

```bash
sudo websuite-host cockpit --adresse https://cockpit.<ihre-domain>
# mit eigenem VPN-Netz zusätzlich zu den privaten Netzen:
sudo websuite-host cockpit --adresse https://cockpit.<ihre-domain> --netze "100.64.0.0/10"
```

Das installiert `cockpit` und `cockpit-pcp` (bringt PCP mit: `pmcd` misst, `pmlogger` schreibt die
Verläufe), schreibt `/etc/cockpit/cockpit.conf` (`Origins` auf die Adresse, `LoginTo = false`,
15 Minuten Leerlauf, Banner), lässt Cockpit nur auf `127.0.0.1:9090` hören
(`/etc/systemd/system/cockpit.socket.d/websuite-lokal.conf`), setzt `pmcd` und `pmproxy` auf
`127.0.0.1` und prüft mit `ss`, dass 9090, 44321 und 44322 nur lokal offen sind.

**2. Caddy:** den ausgegebenen Block in `/etc/caddy/Caddyfile` eintragen — etwa:

```
cockpit.<ihre-domain> {
	@intern remote_ip private_ranges
	handle @intern {
		reverse_proxy 127.0.0.1:9090
	}
	respond "Nur aus dem internen Netz oder dem VPN." 403
}
```

```bash
caddy validate --config /etc/caddy/Caddyfile && systemctl reload caddy
```

**Cockpit gehört nie offen ins Internet.** Von außen ohne VPN antwortet Caddy mit 403. TLS endet in
Caddy; Cockpit nimmt unverschlüsselt nur von 127.0.0.1 an.

**3. Benutzer:** ein eigener Admin-Benutzer mit sudo, nicht root:

```bash
sudo adduser admin-name && sudo usermod -aG sudo admin-name
```

Zweiter Faktor (optional): `sudo apt install libpam-google-authenticator`, als `admin-name`
`google-authenticator` aufrufen (Code in die Authenticator-App), dann in `/etc/pam.d/cockpit` nach
`@include common-auth` die Zeile `auth required pam_google_authenticator.so nullok` — `nullok`
lässt Konten ohne eingerichteten Code noch durch; weglassen, sobald alle einen haben.

**4. WebSuite:** Server → Einstellungen → Cockpit, Adresse `https://cockpit.<ihre-domain>`
speichern (frische Anmeldung). Danach Server → Terminal; die Seite Gesundheit zeigt Verläufe und
„In Cockpit öffnen“. Die Erweiterung auf dem Server muss dafür aktuell sein:
`sudo websuite-host ext-install <archiv-oder-ordner>`.

**pmproxy:** Zeitreihen über seine REST-API (`/series/…`) gibt es nur mit einem Schlüssel-Wert-Server
(Valkey/Redis). Ohne ihn liest die Erweiterung die Archive von `pmlogger` mit `pmrep` — wie Cockpit.

## Protokoll der Anmeldungen und Befehle

```bash
sudo websuite-host protokoll --tage 90
```

Richtet ein: `auditd` mit Regeln je Art — `exec_user` (Befehle angemeldeter Benutzer, auch root nach
der Anmeldung), `exec_service` (Dienste und Container, etwa `www-data` in WordPress), `login`,
`konto`, `sudo`, `ssh`, `cron`, `systemd` (Änderungen an Konten, sudoers, SSH, Cron, Units) —
ausgenommen nur, was die Erweiterung selbst als root ohne Anmeldung jede Minute aufruft. Die Regeln
enden mit `-e 2`: bis zum nächsten Neustart lassen sie sich nicht ändern (`auditctl -D` scheitert);
neue Regeln gelten nach einem Neustart. Dazu das sudo-I/O-Protokoll (`/etc/sudoers.d/websuite-protokoll`,
Aufzeichnungen unter `/var/log/sudo-io`, Wiedergabe mit `sudoreplay`), der Hinweis vor der Anmeldung
(`/etc/issue.net`, für SSH und Cockpit), das Audit-Log rotiert (10 × 50 MB), das Journal und die
sudo-Aufzeichnungen nach `--tage` gelöscht (`websuite-protokoll-aufraeumen.timer`).

In der WebSuite: Server → Protokoll (Anmeldungen, Befehle, Sitzungen; nur Administratoren, jeder
Abruf mit frischer Anmeldung).

- **tlog / cockpit-session-recording** gibt es auf Debian nicht vollständig (`tlog` nur in Debian 12,
  `cockpit-session-recording` gar nicht) — darum sudo-I/O.
- **Nicht erfasst:** was jemand nur innerhalb von PHP tut, ohne ein Programm zu starten — dafür die
  Zugriffslogs des Webservers und eine Prüfung der Dateien (Wazuh, unten).
- **Datenschutz:** Wer auf dem Server arbeitet, muss von der Aufzeichnung wissen (Banner, schriftlich).
  Bei Beschäftigten eine Betriebsvereinbarung bzw. eine dokumentierte Abwägung (DSGVO Art. 6 Abs. 1 f,
  § 26 BDSG) mit Zweck und Aufbewahrung. Passwörter ohne Echo (sudo) werden nicht aufgezeichnet,
  Befehlszeilen mit Passwörtern schon — die WebSuite zeigt sie geschwärzt, auf dem Server stehen sie.
- **root kann die Protokolle löschen.** Nicht löschbar sind sie nur auf einem anderen Server (unten).

## Protokolle auf einem anderen Server

Auf demselben Server kann root alles löschen. Darum gehen Audit-Log, Anmeldungen und sudo **in Echtzeit
an einen anderen Server** — nicht an eine VM auf demselben Proxmox, sondern an eigene Hardware,
erreichbar über das Internet oder das VPN. Was drüben ist, kann ein Angreifer hier nicht mehr ändern.
Unten als Beispiel: Ziel `log.example.org` (IP `203.0.113.20`), dieser Server `server.example.org`
(IP `198.51.100.4`), VPN `10.8.0.0/24`.

**Grundregeln:** TLS mit gegenseitiger Prüfung (eigene CA; jeder prüft den Namen im Zertifikat des
anderen), auf dem Ziel der Port nur für die IP dieses Servers offen, drüben nur anhängen, hier ein
Puffer auf der Platte, wenn das Ziel kurz weg ist. Eingerichtet wird nur auf den Servern, als root
— nie aus der WebSuite. Die WebSuite zeigt nur, ob es läuft.

### 1. Zertifikate erzeugen

Am besten auf einem Rechner, der nicht einer der beiden Server ist (der Schlüssel der CA gehört
nirgends auf einen Server):

```bash
mkdir -p ~/log-ca && cd ~/log-ca && umask 077
# CA, 10 Jahre
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 3650 -subj "/CN=Log-CA" \
  -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -keyout ca.key -out ca.pem
# Ziel (Empfänger) und dieser Server (Absender), je gut 2 Jahre
for name in log.example.org server.example.org; do
  openssl req -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj "/CN=$name" -keyout "$name.key" -out "$name.csr"
  printf 'subjectAltName=DNS:%s\nextendedKeyUsage=serverAuth,clientAuth\nkeyUsage=critical,digitalSignature\n' "$name" >"$name.ext"
  openssl x509 -req -in "$name.csr" -CA ca.pem -CAkey ca.key -CAcreateserial -days 825 -extfile "$name.ext" -out "$name.pem"
done
scp ca.pem log.example.org.pem log.example.org.key root@log.example.org:/root/
scp ca.pem server.example.org.pem server.example.org.key root@server.example.org:/root/
```

### 2. Ziel mit rsyslog (auf `log.example.org`, Debian)

```bash
apt install rsyslog rsyslog-gnutls
install -d -m 700 /etc/rsyslog-tls
install -m 644 /root/ca.pem /etc/rsyslog-tls/ca.pem
install -m 644 /root/log.example.org.pem /etc/rsyslog-tls/ziel.pem
install -m 600 /root/log.example.org.key /etc/rsyslog-tls/ziel.key
cat >/etc/rsyslog.d/50-websuite-empfang.conf <<'CONF'
global(DefaultNetstreamDriver="gtls"
       DefaultNetstreamDriverCAFile="/etc/rsyslog-tls/ca.pem"
       DefaultNetstreamDriverCertFile="/etc/rsyslog-tls/ziel.pem"
       DefaultNetstreamDriverKeyFile="/etc/rsyslog-tls/ziel.key")
# Nur Absender mit Zertifikat der eigenen CA und diesem Namen.
module(load="imtcp" StreamDriver.Name="gtls" StreamDriver.Mode="1" StreamDriver.AuthMode="x509/name"
       PermittedPeer=["server.example.org"])
template(name="fernDatei" type="string" string="/var/log/fern/%HOSTNAME%/%$YEAR%-%$MONTH%-%$DAY%.log")
ruleset(name="fern") {
  action(type="omfile" dynaFile="fernDatei" dirCreateMode="0750" fileCreateMode="0640")
  stop
}
input(type="imtcp" port="6514" ruleset="fern")
CONF
rsyslogd -N1 && systemctl restart rsyslog
# Firewall: 6514 nur für diesen Server, SSH nur aus dem VPN
apt install ufw
ufw default deny incoming
ufw allow from 10.8.0.0/24 to any port 22 proto tcp
ufw allow from 198.51.100.4 to any port 6514 proto tcp
ufw enable
# Nur anhängen: fertige Tage lassen sich nicht mehr ändern oder löschen (auch nicht von root ohne chattr -a)
echo '15 0 * * * root find /var/log/fern -name "*.log" -mtime +0 -exec chattr +a {} +' >/etc/cron.d/fern-anhaengen
```

Der Absender kommt nur mit gültigem Zertifikat herein; auf dem Ziel gibt es keinen Zugang für ihn
außer dem Port 6514. Aufbewahren und Löschen alter Tage geht nur auf dem Ziel (`chattr -a`, dann
archivieren).

### 3. Weitergabe auf diesem Server

```bash
sudo websuite-host protokoll --tage 90          # falls noch nicht geschehen (auditd, sudo-I/O)
sudo websuite-host protokoll --weiterleiten log.example.org:6514 \
  --ca /root/ca.pem --cert /root/server.example.org.pem --key /root/server.example.org.key
```

Das richtet `rsyslog` mit `rsyslog-gnutls` ein (`/etc/rsyslog.d/60-websuite-weiterleiten.conf`):

- **Quellen:** das Audit-Log (`/var/log/audit/audit.log` über `imfile`, Zeile für Zeile, mit Stand —
  nach einem Neustart geht es dort weiter), aus dem Journal (`imjournal`) die Anmeldungen (`sshd`,
  `cockpit-session`, `login`, `systemd-logind`) und `sudo`/`su` — mit der Kennung der Aufzeichnung
  (`TSID`). Die Aufzeichnungen selbst bleiben hier. Was sonst ins Journal geht, bleibt, wie es war.
- **TLS mit gegenseitiger Prüfung:** `gtls`, das Ziel muss ein Zertifikat der eigenen CA mit dem Namen
  `log.example.org` zeigen (`StreamDriverAuthMode="x509/name"`). Mit einer IP als Ziel `--name
  log.example.org`; statt des Namens geht auch der Fingerabdruck (`--fingerabdruck SHA256:…`, aus
  `openssl x509 -noout -fingerprint -sha256 -in log.example.org.pem`). Zertifikat und Schlüssel liegen
  root-eigen unter `/etc/websuite-weiterleiten/`; `websuite-host` prüft vorher, ob sie zusammengehören
  und von der CA stammen.
- **Puffer:** ist das Ziel weg, sammelt rsyslog auf der Platte (`/var/spool/rsyslog/websuite_fern.*`,
  höchstens `--puffer` MB, Vorgabe 2048) und schickt den Rest hinterher, auch nach einem Neustart.
  Ist der Puffer voll, verwirft rsyslog das Neueste — die WebSuite meldet das.
- **Zähler:** jede Minute nach `/var/log/websuite-weiterleiten/stats.json` (`impstats`); daraus liest
  die Erweiterung neben Libre Workspace den Zustand (`/api/v2/protocol/forwarding/`).
- Wiederholbar; jede geänderte Datei wird vorher gesichert. Abschalten:
  `sudo websuite-host protokoll --aus` (die Dateien gehen nach `/var/backups/websuite-host/`).
- Braucht rsyslog ab 8.2108 (Debian 12) und rsyslog mit Root-Rechten (wie auf Debian üblich).

Prüfen: auf dem Ziel `tail -f /var/log/fern/server/*.log` (die Prüfnachricht von `websuite-host` kommt
sofort), hier `tail -n 3 /var/log/websuite-weiterleiten/stats.json` und `journalctl -u rsyslog -n 20`
(Fehler bei TLS stehen dort).

**In der WebSuite:** Server → Gesundheit, Abschnitt **Sicherheit** → „Weitergabe der Protokolle“: Ziel,
zuletzt übergeben, wartende Meldungen, Puffer auf der Platte. Geht länger als die Schwelle nichts
hinüber, obwohl etwas wartet (Vorgabe 15 Minuten, Server → Einstellungen), wird der Punkt rot, und
Administratoren bekommen eine Meldung in der Glocke; für Automationen das Ereignis
`libreworkspace.protokoll.weitergabe_haengt`.

### 4. Optional: Wazuh auf dem Ziel

Wazuh wertet aus, was rsyslog nur ablegt: Dateiintegrität, Rootkits, auditd und Logs, mit Alarmen.
Manager, Indexer und Dashboard laufen per Docker Compose auf dem Ziel (braucht etwa 8 GB RAM), der
Agent auf diesem Server.

```bash
# auf log.example.org
sysctl -w vm.max_map_count=262144 && echo vm.max_map_count=262144 >/etc/sysctl.d/90-wazuh.conf
git clone -b v4.9.2 https://github.com/wazuh/wazuh-docker.git && cd wazuh-docker/single-node
docker compose -f generate-indexer-certs.yml run --rm generator
# Vor dem ersten Start die Passwörter von admin und wazuh-wui ändern (Anleitung von wazuh-docker,
# „Change the password of Wazuh users“) - die Vorgaben stehen im Netz.
docker compose up -d
# Firewall: Docker umgeht ufw - darum in der Kette DOCKER-USER. 1514/1515 (Agent), 55000 (API) und
# 9200 (Indexer) nur für diesen Server, 443 (Dashboard) nur aus dem VPN.
for p in 1514 1515 55000 9200; do
  iptables -I DOCKER-USER -i eth0 -p tcp -m conntrack --ctorigdstport $p ! -s 198.51.100.4 -j DROP
done
iptables -I DOCKER-USER -i eth0 -p tcp -m conntrack --ctorigdstport 443 ! -s 10.8.0.0/24 -j DROP
apt install iptables-persistent && netfilter-persistent save
```

Agent auf diesem Server (Debian):

```bash
curl -s https://packages.wazuh.com/key/GPG-KEY-WAZUH | gpg --no-default-keyring --keyring gnupg-ring:/usr/share/keyrings/wazuh.gpg --import
chmod 644 /usr/share/keyrings/wazuh.gpg
echo "deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main" >/etc/apt/sources.list.d/wazuh.list
apt update && WAZUH_MANAGER="log.example.org" WAZUH_AGENT_NAME="server" apt install wazuh-agent
# auditd an Wazuh: in /var/ossec/etc/ossec.conf innerhalb von <ossec_config>
#   <localfile><log_format>audit</log_format><location>/var/log/audit/audit.log</location></localfile>
systemctl enable --now wazuh-agent
```

Der Agent puffert selbst, wenn der Manager kurz fehlt.

**Nur lesende Zugänge für die WebSuite** — nie `admin` oder `wazuh-wui`:

```bash
# Wazuh-API: Benutzer websuite-leser mit der Rolle readonly
TOKEN=$(curl -sk -u wazuh-wui:<passwort> -X POST "https://localhost:55000/security/user/authenticate?raw=true")
curl -sk -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -X POST https://localhost:55000/security/users \
  -d '{"username":"websuite-leser","password":"<Passwort, 8-64 Zeichen, Groß/klein, Ziffer, Zeichen>"}'
USER_ID=$(curl -sk -H "Authorization: Bearer $TOKEN" "https://localhost:55000/security/users?search=websuite-leser" | python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["affected_items"][0]["id"])')
ROLE_ID=$(curl -sk -H "Authorization: Bearer $TOKEN" "https://localhost:55000/security/roles?search=readonly" | python3 -c 'import json,sys; print([r["id"] for r in json.load(sys.stdin)["data"]["affected_items"] if r["name"]=="readonly"][0])')
curl -sk -H "Authorization: Bearer $TOKEN" -X POST "https://localhost:55000/security/users/$USER_ID/roles?role_ids=$ROLE_ID"
# Indexer: Rolle, die nur wazuh-alerts-* lesen darf, und Benutzer websuite-leser
curl -sk -u admin:<passwort> -H 'Content-Type: application/json' -X PUT https://localhost:9200/_plugins/_security/api/roles/websuite_leser \
  -d '{"cluster_permissions":["cluster_composite_ops_ro"],"index_permissions":[{"index_patterns":["wazuh-alerts-*"],"allowed_actions":["read"]}]}'
curl -sk -u admin:<passwort> -H 'Content-Type: application/json' -X PUT https://localhost:9200/_plugins/_security/api/internalusers/websuite-leser \
  -d '{"password":"<anderes Passwort>"}'
curl -sk -u admin:<passwort> -H 'Content-Type: application/json' -X PUT https://localhost:9200/_plugins/_security/api/rolesmapping/websuite_leser \
  -d '{"users":["websuite-leser"]}'
# Zertifikate für die WebSuite: CA des Indexers und das (selbst signierte) Zertifikat der API
cat config/wazuh_indexer_ssl_certs/root-ca.pem
docker compose exec wazuh.manager cat /var/ossec/api/configuration/ssl/server.crt
docker compose exec wazuh.manager openssl x509 -noout -subject -in /var/ossec/api/configuration/ssl/server.crt
```

**In der WebSuite** (Erweiterung „Wazuh“ unter Server → Einstellungen einschalten):

1. Einstellungen → Verbindungen → „Wazuh-API“: Adresse `https://log.example.org:55000`, Benutzer
   `websuite-leser`, Passwort; als eigenes CA-Zertifikat das Zertifikat der API (oben), als „Name im
   Zertifikat“ der `CN` daraus. Prüfen.
2. „Wazuh-Indexer (Alarme)“: `https://log.example.org:9200`, `websuite-leser`, Passwort; CA
   `root-ca.pem`, Name im Zertifikat `wazuh.indexer`. Prüfen.
3. Server → Einstellungen → Wazuh: beide Verbindungen wählen, Agent `server`, Alarme ab Stufe 7,
   Melden ab Stufe 12.

Ändern der Verbindungen und der Einstellung verlangt eine frische Anmeldung; das Passwort kommt nie
zurück in den Browser. Die Wazuh-API selbst liefert **keine Alarme** (die liegen nur im Indexer) —
ohne Indexer zeigt die WebSuite den Agenten und die zuletzt geänderten Dateien, aber keine Alarme.
Server → Gesundheit → Sicherheit zeigt dann den Agenten, die Alarme der letzten 24 Stunden und die
zuletzt geänderten Dateien; ab der Meldestufe gibt es eine Meldung in der Glocke und das Ereignis
`libreworkspace.wazuh.alarm`.

## Grenzen im Container

- **Erweiterung für Libre Workspace:** Sie läuft auf dem Server von Libre Workspace mit
  Root-Rechten (Benutzer, Sicherungen, Dienste, Gesundheit) und lässt sich aus dem Container nicht
  einrichten. WebSuite im Container verbindet sich mit einer dort eingerichteten Erweiterung
  (`WEBSUITE_LW_EXT_URL`, `WEBSUITE_LW_EXT_KEY`) oder läuft ohne sie — siehe unten.
- **Apps mit eigenem Docker-Installer** (etwa Frappe aus dem Store) installiert WebSuite im
  Container nicht – der Container hat keinen Zugriff auf Docker, und so soll es bleiben. Solche
  Apps als eigene Compose-App daneben starten – für Frappe mit ERPNext gibt es dafür
  `compose.frappe.yaml` (siehe „Mit ERPNext“).
- **Updates aus der App** gibt es nicht; ein Update ist ein neues Image (siehe oben).
- **Community-Module aus dem Store** gehen: sie landen im Volume und überstehen ein neues Image.
  Die Module der WebSuite selbst kommen nur mit dem Image.

## Selbst bauen

Aus der Wurzel des Repositorys (braucht etwa 4 GB Speicher):

```
docker build -f products/websuite/docker/Containerfile -t websuite:local .
```

oder hier im Ordner `docker compose -f compose.yaml -f compose.build.yaml up -d --build`.

---

WebSuite baut auf modulstack.app auf und steht unter der AGPL-3.0-or-later (siehe `LICENSE` und
`licenses/` im Repository).
