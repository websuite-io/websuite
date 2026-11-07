# Server 0.1.5: Cockpit und Daten aus dem System

**Status:** 🚧 Stufen 1–4 gebaut am 30.10.2026, Handtests offen. Entschieden am 30.10.2026. **Braucht Core:** 1.3 (Erweiterungen der Module,
frische Anmeldung, Diagramme). **Braucht die Erweiterung auf dem Server:** neue Endpunkte unter
`/api/v2/health/` und `/api/v2/protocol/` — die Erweiterung muss mit aktualisiert werden
([`server/README.md`](../../../../../modules/libreworkspace/server/README.md)).

## Neu in dieser Version

- **Neu:** **Terminal mit Cockpit:** Unter Server → Terminal öffnest du Cockpit im eigenen Tab – Terminal, Dienste, Logs, Speicher – und siehst, ob Cockpit läuft. Die Adresse trägst du unter Server → Einstellungen ein; die WebSuite kennt dein Cockpit-Passwort nicht.
- **Neu:** **Verläufe:** Die Seite Gesundheit zeigt CPU, Arbeitsspeicher, Last, Platte und Netz über eine Stunde, 24 Stunden oder 7 Tage – aus denselben Messdaten wie Cockpit.
- **Neu:** **Platten mit SMART:** Jede Platte mit Zustand, Temperatur, Betriebsstunden und auffälligen Werten, dazu RAID und LVM.
- **Neu:** **Updates, Dienste und Timer:** Ausstehende Updates mit den Sicherheitsupdates zuerst, fehlgeschlagene Dienste und alle Timer mit letztem und nächstem Lauf.
- **Neu:** **Protokoll:** Unter Server → Protokoll siehst du, wer sich über SSH oder Cockpit angemeldet hat, welche Befehle liefen – auch in Containern – und was in sudo-Sitzungen passierte; als CSV exportierbar.
- **Neu:** **In Cockpit öffnen:** An Platten, Diensten und Verlauf springt ein Knopf direkt an die passende Stelle in Cockpit.
- **Neu:** **Protokolle auf einem anderen Server:** Anmeldungen, Befehle und sudo gehen verschlüsselt an einen anderen Server, wo sie niemand von hier aus löschen kann. Unter Gesundheit → Sicherheit siehst du, ob die Weitergabe läuft; hängt sie, wird der Punkt rot und du bekommst eine Meldung.
- **Neu:** **Wazuh:** Alarme, der Agent des Servers und zuletzt geänderte Dateien aus Wazuh stehen in der Gesundheit unter Sicherheit; ab der eingestellten Stufe kommt eine Meldung in die Glocke.
- **Neu:** **Widget Platten:** Auf dem Dashboard warnt ein Widget, wenn eine Platte, ein RAID oder ein Volume auffällig wird.

### Backend

- **Neu:** **`websuite-host cockpit`:** richtet Cockpit und PCP ein, nur auf 127.0.0.1, und gibt den Block für Caddy aus (nur private Netze und VPN).
- **Neu:** **`websuite-host protokoll`:** richtet auditd (Regeln je Art, gesperrt mit `-e 2`), das sudo-I/O-Protokoll, den Hinweis vor der Anmeldung und die Aufbewahrung ein.
- **Neu:** **Neue Endpunkte auf dem Server:** `/api/v2/health/system/`, `/health/history/`, `/health/cockpit/` und `/api/v2/protocol/…` – die Erweiterung auf dem Server muss aktualisiert werden (`websuite-host ext-install`).
- **Neu:** **`websuite-host protokoll --weiterleiten`:** rsyslog mit TLS und gegenseitiger Prüfung, Puffer auf der Platte, Zähler für die WebSuite; `--aus` schaltet ab. Neuer Endpunkt `/api/v2/protocol/forwarding/` – die Erweiterung auf dem Server muss aktualisiert werden.
- **Neu:** **Verbindungen „Wazuh-API“ und „Wazuh-Indexer“** unter Einstellungen → Verbindungen, mit eigenem CA-Zertifikat und Namen im Zertifikat.
- **Behoben:** **Prüfung der Eingaben in `websuite-host`:** ein Wert mit Zeilenumbruch kam an der Prüfung vorbei in die Konfiguration von Cockpit.
- **Behoben:** **Passwörter in Befehlszeilen:** Das Schwärzen erkennt jetzt `mysql -pGeheim`, `sshpass -p …` und `--password …` – auch in Logs der Prüfung.

Ein Terminal auf dem Server aus der WebSuite heraus, die Daten des Systems in der Gesundheit und
ein Protokoll, wer sich wann angemeldet und was ausgeführt hat.

## Entscheidung

- **Terminal mit Cockpit**, nicht als eigener Terminal in der WebSuite. Cockpit ist auf Debian
  ein Paket, bringt Terminal, Logs, Dienste und Platten mit und meldet mit den Linux-Konten des
  Servers an (PAM). Die WebSuite verlinkt nur dorthin und speichert **keine Zugangsdaten** für
  Cockpit.
- **Daten in die Gesundheit nicht über Cockpit.** Cockpit hat keine offizielle API für fremde
  Programme; die WebSuite bräuchte dafür Root-Zugangsdaten. Stattdessen liest die Erweiterung neben
  Libre Workspace (läuft schon als root auf dem Server) **dieselben Quellen** direkt: systemd,
  Journal, Platten (SMART, RAID, LVM), Paketverwaltung und **PCP** (Performance Co-Pilot) — die
  Messdaten, die Cockpit für seine Verläufe nutzt.
- **Ohne Cockpit und PCP** bleibt die Gesundheit wie in 0.1.3 (eigene Messung der Erweiterung);
  die Seite sagt dann „Mit Cockpit und PCP gibt es Verläufe“.
- **Kein Einbetten.** Cockpit erlaubt das Einbetten einzelner Seiten (`/cockpit/@localhost/system/terminal.html`)
  nur vom selben Ursprung (es schickt `X-Frame-Options: sameorigin`). Dafür müsste Cockpit unter
  der Adresse der WebSuite laufen — ein Fehler in einem der beiden reichte dann bis zur Root-Shell.
  Cockpit bleibt auf eigener Adresse und öffnet sich **in einem eigenen Tab**.

## Aufteilung

| Aufgabe | Wo | Warum |
|---|---|---|
| Terminal | Cockpit | Root-Shell im Browser, mit eigener Anmeldung |
| Logs (Journal) ansehen und filtern | Cockpit; Auszüge in der Gesundheit | Cockpit kann suchen und folgen |
| Dienste und Timer ansehen, neu starten | Cockpit; Zustand in der Gesundheit | Eingreifen nur in Cockpit |
| Platten, SMART, RAID, LVM | Cockpit zum Eingreifen; Zustand in der Gesundheit | Lesen in der WebSuite, Ändern dort |
| Verläufe (CPU, RAM, Platte, Netz) | Gesundheit (aus PCP) | dieselben Daten wie Cockpit |
| Ausstehende Updates | Gesundheit (nur lesen); einspielen über Libre Workspace / [0.7](../v0-7/index.md) | |
| Netzwerk | **nicht** Cockpit — Libre Workspace ([0.6](../v0-6/index.md), [0.7](../v0-7/index.md)) | Libre Workspace verwaltet IP und Namen |
| Benutzer | **nicht** Cockpit — Libre Workspace / Samba ([0.4](../v0-4/index.md)) | Konten liegen im Samba-AD |
| Container | **nicht** Cockpit — Libre Workspace (Docker) | Apps gehören Libre Workspace |
| VMs | **nicht** Cockpit — Proxmox | |

## Stufe 1: Cockpit einrichten

- **`websuite-host cockpit`** (Hilfsprogramm auf dem Server, root, Debian): installiert `cockpit`
  und `cockpit-pcp` (Verläufe; zieht `pcp` mit), schreibt `/etc/cockpit/cockpit.conf` (`Origins`
  auf die Adresse von Cockpit, `LoginTitle`, Anmeldung nur über TLS hinter dem Proxy:
  `ProtocolHeader`/`ForwardedForHeader`), lässt Cockpit nur auf `127.0.0.1:9090` hören
  (Drop-in für `cockpit.socket`), prüft PCP (`pmcd`, `pmlogger`, `pmproxy` nur auf `127.0.0.1`)
  und gibt den Block für Caddy aus. Wiederholbar; eine geänderte Datei wird vorher gesichert.
  Kein Netzwerk, keine Benutzer.
- **Caddy:** eigene Adresse (etwa `cockpit.example.org`), Websockets, Zugang **nur aus privaten
  Netzen oder dem VPN** (`remote_ip private_ranges` oder eigene Netze), sonst 403. Cockpit gehört
  nie offen ins Internet.
- **Anmeldung:** ein vorhandenes Linux-Konto mit `sudo` (eigener Admin-Benutzer, nicht root); zweiter
  Faktor optional über `libpam-google-authenticator`.
- **WebSuite:** Erweiterung `libreworkspace.cockpit` des Moduls — Seite **Terminal** (Server →
  Terminal) mit Status-Punkt und „In Cockpit öffnen“ für Terminal, Dienste, Logs, Speicher; auf der
  Seite Gesundheit derselbe Sprung. Die Adresse von Cockpit ist eine Einstellung (Server →
  Einstellungen): nur Administratoren, nur mit Sitzung, frische Anmeldung zum Ändern, nur `https://`.
  Ob Cockpit läuft, sagt die Erweiterung auf dem Server (`cockpit.socket`, Port 9090 auf 127.0.0.1) —
  ein Abruf von außen sähe nur das 403 des Proxys.

## Stufe 2: Daten aus dem System in die Gesundheit

| Abschnitt | Quelle (Erweiterung, nur lesen) |
|---|---|
| **Verlauf** 1 h / 24 h / 7 Tage: CPU, Last, RAM, Platte, Netz | PCP: `pmproxy` REST (`/series/query`, braucht einen Schlüssel-Wert-Server wie Valkey) — sonst die Archive von `pmlogger` mit `pmrep` (so liest auch Cockpit) |
| **Platten**: SMART je Platte (Zustand, Temperatur, Fehler), RAID, LVM | `smartctl -j` (ohne smartmontools „nicht verfügbar“), `/proc/mdstat`, `lvs --reportformat json` |
| **Updates**: ausstehende Pakete, Sicherheitsupdates hervorgehoben | `apt list --upgradable` (liest den Paket-Cache, aktualisiert ihn nicht) |
| **Dienste und Timer**: fehlgeschlagene Units, Timer mit letztem und nächstem Lauf | `systemctl list-units --failed`, `systemctl list-timers --all` (JSON) |

Jeder Aufruf ohne Shell, mit Frist und Größengrenze, Ausgaben geschwärzt (`redact.py`), nur
Administratoren. `pmproxy` nur auf `127.0.0.1:44322`.

## Stufe 3: Protokoll der Anmeldungen und Befehle

Gewünscht am 30.10.2026: festhalten, wer sich über SSH oder Cockpit angemeldet hat, welche Befehle
liefen und was dabei herauskam — auch von Angreifern, die über SSH oder eine Lücke in einer App
(etwa WordPress) hereinkommen.

| Was | Wie (auf dem Server, `websuite-host protokoll`) | Schlüssel (`-k`) |
|---|---|---|
| **Anmeldungen** SSH und Cockpit: wer, wann, von wo, Erfolg/Fehlschlag | Journal (`sshd`, `cockpit-session`), dazu auditd auf `lastlog`/`faillog` | `login` |
| **Befehle angemeldeter Benutzer** (`auid >= 1000` und root nach Anmeldung) | auditd, `execve` | `exec_user` |
| **Befehle von Diensten und Containern** (`www-data`, Prozesse in Docker — der Kernel des Servers sieht sie) | auditd, `execve` ohne Anmeldung (`auid` unset) | `exec_service`; die Erweiterung erkennt Container am AppArmor-Profil `docker-default` und zeigt sie als „Container“ |
| **Änderungen an Konten, sudo, SSH, Cron, systemd** | auditd, Dateiwachen auf `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/sudoers*`, `sshd_config*`, `authorized_keys`, Cron, `/etc/systemd/system` | `konto`, `sudo`, `ssh`, `cron`, `systemd` |
| **Ein- und Ausgabe ganzer Sitzungen** mit Root-Rechten | sudo-I/O-Protokoll (`log_input`, `log_output`, `iolog_dir=/var/log/sudo-io`), Wiedergabe mit `sudoreplay` | — |

- **Lärm:** ausgenommen sind nur Programme, die die Erweiterung selbst jede Minute als root ohne
  Anmeldung aufruft (`docker`, `systemctl`, `journalctl`, `smartctl`, `apt`, `pmrep`, `lvm`,
  `ausearch`, `sudoreplay`) — für `www-data` oder einen Container gilt die Ausnahme nicht. Health-Checks
  der Container bleiben drin; das Volumen begrenzt die Rotation.
- **Gesperrt:** die Regeln enden mit `-e 2` — bis zum nächsten Neustart lassen sie sich nicht
  ändern oder abschalten (`auditctl -D` scheitert). Regeln ändern heißt dann: Datei ändern, neu starten.
- **tlog und cockpit-session-recording** (Wiedergabe in Cockpit) gibt es auf Debian nicht
  vollständig: `tlog` nur in Debian 12 (bookworm), nicht in 13 (trixie); `cockpit-session-recording`
  in keiner Debian-Version. Deshalb das sudo-I/O-Protokoll — es zeichnet alles auf, was mit
  `sudo` (auch `sudo -i`) läuft; was ein Benutzer ohne sudo tut, steht nur als Befehl im Audit-Log.
- **Was auditd nicht sieht:** was ein Angreifer nur innerhalb von PHP tut, ohne ein Programm zu
  starten (Dateien schreiben, Datenbank lesen). Dafür braucht es die Zugriffslogs des Webservers und
  eine Prüfung der Dateien (Stufe 4, Wazuh).
- **Aufbewahrung:** 90 Tage (einstellbar, `--tage`), Platzgrenze für das Audit-Log (10 × 50 MB,
  rotiert), alte Sitzungen räumt ein Timer auf.
- **Hinweis vor der Anmeldung:** Banner für SSH (`/etc/issue.net`) und Cockpit, dass Sitzungen
  aufgezeichnet werden.
- **WebSuite:** Erweiterung `libreworkspace.protokoll` — Seite **Protokoll** (Server → Protokoll):
  Anmeldungen, Befehle, Sitzungen mit Wiedergabe als Text; Filter nach Benutzer, Art und Zeitraum;
  Export als CSV. Nur Administratoren, nur mit Sitzung, frische Anmeldung.

### Datenschutz

- Wer auf dem Server arbeitet, muss wissen, dass Befehle und Sitzungen aufgezeichnet werden
  (Banner, schriftlicher Hinweis). Bei Beschäftigten braucht es eine Rechtsgrundlage — in der
  Regel eine Betriebsvereinbarung oder eine dokumentierte Abwägung nach DSGVO Art. 6 Abs. 1 f
  bzw. § 26 BDSG; Zweck (Nachvollziehbarkeit von Eingriffen, Erkennen von Angriffen) und
  Aufbewahrung festhalten.
- Passwörter, die ohne Echo eingegeben werden (Passwortabfrage von `sudo`), zeichnet sudo nicht
  auf. **Befehlszeilen mit Geheimnissen** (`mysql -pGeheim`, `curl -H "Authorization: …"`) stehen
  im Audit-Log und in der Ausgabe — die Erweiterung schwärzt bekannte Muster, bevor sie den Server
  verlassen; im Protokoll auf dem Server bleiben sie.

## Stufe 4: Protokolle auf einem anderen Server

**Auf demselben Server ist nichts unlöschbar** — root (und ein Angreifer mit Root-Rechten) kann
Protokolle löschen, auch nach `-e 2` nach einem Neustart. Eine Kopie in der WebSuite liefe auf
demselben Server und ist deshalb **nicht manipulationssicher**; sie wäre nur bequemer. Auch eine VM
auf demselben Proxmox teilt sich Hardware und Verwaltung — das Ziel ist deshalb ein **anderer
Server**, über das Internet oder das VPN.

- **Weitergabe in Echtzeit, nur anhängen:** `rsyslog` (Journal, Audit-Log) bzw. `audisp-remote`
  (Audit-Ereignisse) — oder der Wazuh-Agent. Was einmal drüben ist, kann ein Angreifer auf diesem
  Server nicht mehr ändern.
- **Nur mit TLS und gegenseitiger Prüfung:** Client-Zertifikat dieses Servers (rsyslog `gtls`,
  `StreamDriverAuthMode=x509/name`) bzw. der Schlüssel des Wazuh-Agenten; das Zertifikat des Ziels
  ist festgelegt (eigene CA, Name geprüft). Auf dem Ziel ist der Port per Firewall nur für die IP
  dieses Servers offen.
- **Nichts geht verloren:** ist das Ziel kurz weg, puffert `rsyslog` auf der Platte (Disk-Queue,
  Grenze in MB) bzw. `audisp-remote` in seiner Warteschlange; danach geht der Rest hinterher.
- **Alarm in der Gesundheit**, wenn die Weitergabe hängt (Warteschlange wächst, letzte erfolgreiche
  Übergabe zu alt) — die Erweiterung liest den Zustand der Warteschlange.
- **Optional Wazuh:** Manager auf dem anderen Server (Docker Compose), Agent auf diesem —
  Dateiintegrität, Rootkits, Auswertung von auditd und Logs, Alarme. Die WebSuite zeigt die Alarme
  aus der Wazuh-API in der Gesundheit (Erweiterung `libreworkspace.wazuh`).
- `websuite-host protokoll --weiterleiten <host:port>` richtet die Weitergabe ein. Die Anleitung für
  den Zielserver (rsyslog-Empfänger oder Wazuh-Manager mit Docker Compose), die Zertifikate und die
  Firewall steht im [Docker-README](../../../../../products/websuite/docker/README.md#protokolle-auf-einem-anderen-server).

## Sicherheit

- **Nur lesen.** Keiner der neuen Endpunkte schreibt auf dem Server; Eingreifen geht nur in
  Cockpit, mit eigener Anmeldung.
- Keine Zugangsdaten zu Cockpit in der WebSuite, kein Einbetten (siehe Entscheidung).
- Router `/api/libreworkspace/cockpit` und `/api/libreworkspace/protokoll` nur mit Sitzung
  (`session_only`, im Sicherheitsvertrag); die Adresse von Cockpit und alle Inhalte des Protokolls
  mit frischer Anmeldung — auf einer Demo damit gesperrt. Links aus der Einstellung mit `safeHref`,
  nur `https://`, ohne Benutzer und Passwort in der Adresse.
- **Weitergabe nur auf dem Server:** Ziel, Zertifikate und Puffer stellt nur `websuite-host` als root ein;
  die WebSuite liest den Zustand (`GET /api/libreworkspace/protokoll/weitergabe`, ohne frische
  Anmeldung, weil es nur Zahlen sind) und stellt nur die Schwelle des Alarms ein (frisch angemeldet).
  Werte für `websuite-host` werden als ganzer Wert geprüft, bevor sie in eine Konfiguration gehen.
- **Wazuh nur lesend:** Zugänge sind Verbindungen des Core (Geheimnis nie lesbar, Ändern frisch
  angemeldet), TLS immer geprüft — gegen das System oder nur gegen das eigene CA-Zertifikat. Empfohlen
  sind eigene Benutzer mit Leserolle (API: `readonly`, Indexer: nur `wazuh-alerts-*` lesen). An den
  Browser gehen Regel, Stufe, Zeit und Pfad, nicht der volle Logtext. Router `/api/libreworkspace/wazuh`
  nur mit Sitzung.
- In der Erweiterung: Programme ohne Shell, mit Frist, Ausgabe begrenzt; Gerätenamen aus `smartctl
  --scan` und Kennungen von Sitzungen werden geprüft, bevor sie in einen Aufruf gehen; alles
  geschwärzt.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Stufe 1: `websuite-host cockpit` (Pakete, `cockpit.conf`, nur 127.0.0.1, PCP prüfen, Caddy-Block) | ½ Tag | ✅ |
| Stufe 1: Erweiterung `libreworkspace.cockpit` (Einstellung, Seite Terminal, Sprung aus der Gesundheit, Zustand über die Erweiterung) | 1 Tag | ○✅ |
| Stufe 2: Erweiterung auf dem Server: `health/system/` (SMART, RAID, LVM, Updates, Units, Timer), `health/history/` (pmproxy, sonst pmrep), `health/cockpit/` | 1½ Tage | ○✅ |
| Stufe 2: Seite Gesundheit: Verlauf, Platten, Updates, Dienste und Timer | 1 Tag | ○✅ |
| Stufe 3: `websuite-host protokoll` (auditd mit Schlüsseln je Art und `-e 2`, sudo-I/O, Banner, Aufbewahrung) | ½ Tag | ○✅ |
| Stufe 3: Erweiterung auf dem Server `protocol/` (Anmeldungen, Befehle, Sitzungen, Wiedergabe als Text) und Erweiterung `libreworkspace.protokoll` (Seite, Filter, Export) | 1½ Tage | ○✅ |
| Stufe 4: Weitergabe an einen anderen Server (`rsyslog` mit TLS und Client-Zertifikat, Disk-Queue), `websuite-host protokoll --weiterleiten` | 1 Tag | ✅ |
| Stufe 4: Alarm in der Gesundheit, wenn die Weitergabe hängt | ½ Tag | ✅ |
| Stufe 4: Wazuh-Manager auf dem anderen Server (Anleitung); Erweiterung `libreworkspace.wazuh` (Alarme in der Gesundheit) | 2 Tage | ✅ |
| Stufe 4: Widget „Platten“ mit SMART-Warnung | ¼ Tag | ✅ |
| Später: Kopie des Protokolls in der WebSuite (bequem, nicht manipulationssicher) | 1 Tag | ○ |
| Später: Alarm, wenn der Wazuh-Agent getrennt ist (heute nur der Punkt in der Gesundheit) | ¼ Tag | ○ |

Erledigt (Stufen 1–3): 30.10.2026.

- **Erweiterung auf dem Server:** `system_health.py` (SMART aus `smartctl --scan-open -j` und
  `smartctl -j -H -i -A`, Geräte vorher geprüft; RAID aus `/proc/mdstat`; LVM aus `lvs` als JSON;
  `apt list --upgradable`; `systemctl list-units --failed` und `list-timers` als JSON; Cockpit und
  PCP aus `systemctl show` und einem Blick auf 127.0.0.1:9090), `pcp_history.py` (pmproxy
  `/series/ping` und `/series/query`, sonst `pmrep -a <archive> -r -o csv`; Zähler werden zu Raten),
  `protocol.py` (Journal als JSON, `ausearch -k exec_user|exec_service`, `sudoreplay -l` und
  `sudoreplay -n`; große Ausgaben über eine Datei, gelesen wird nur das Ende). Tests
  `tests/test_system_data.py` mit gemockten Ausgaben, auch kaputten und riesigen.
- **pmproxy:** `/pmapi/fetch` kennt nur den Augenblick; Zeitreihen über `/series/…` gibt es nur mit
  einem Schlüssel-Wert-Server (Valkey/Redis). `websuite-host cockpit` richtet keinen ein — der
  Normalfall ist deshalb `pmrep` auf den Archiven von `pmlogger`, so wie Cockpit selbst liest.
- **Modul:** `health_api.py` mit `/system` und `/history` (nur Administratoren); öffentliche
  Schnittstelle `extension_get` / `ExtensionUnavailable` für die Erweiterungen. Erweiterungen
  `libreworkspace.cockpit` und `libreworkspace.protokoll` mit Seite, Einstellung, Router
  (`session_only`) und „aus heißt aus“-Test.
- **Sicherheit:** eigene Prüfung — Fund: Passwörter als Option in Befehlszeilen wurden nicht
  geschwärzt (Commit „Sicherheit: …“ mit Test). Die Kennung einer sudo-Sitzung und Benutzernamen
  werden im Modul und auf dem Server geprüft; der Export als CSV setzt vor Formeln ein `'`.
- **Offen (damals):** Stufe 4, Widget, Alarm – erledigt mit Stufe 4.

Erledigt (Stufe 4): 30.10.2026.

- **`websuite-host protokoll --weiterleiten <host:port> --ca --cert --key`** (`[--name | --fingerabdruck]
  [--puffer MB]`, `--aus`): prüft Zertifikat, Schlüssel und CA mit `openssl` und legt sie root-eigen unter
  `/etc/websuite-weiterleiten/`; schreibt `/etc/rsyslog.d/60-websuite-weiterleiten.conf` mit `omfwd` über
  `gtls` (`x509/name` oder `x509/fingerprint`), `StreamDriver.CAFile/CertFile/KeyFile` je Aktion (rsyslog ab
  8.2108), Disk-assisted Queue (`websuite_fern`, `maxDiskSpace`, `saveOnShutdown`, unbegrenzt wiederholen),
  Quellen `imfile` (Audit-Log) und `imjournal` (nur Anmeldungen, sudo, su; der Rest bleibt, wie er war),
  `impstats` jede Minute nach `/var/log/websuite-weiterleiten/stats.json` (logrotate). `rsyslogd -N1`
  vor dem Neustart, sonst zurück. Gewählt: `imfile` statt `audisp-syslog` – braucht kein weiteres Paket
  und setzt nach einem Neustart an derselben Stelle fort.
- **Erweiterung auf dem Server:** `forwarding.py`, `GET /api/v2/protocol/forwarding/` (30 s
  zwischengespeichert): Einstellung aus `/etc/websuite-weiterleiten.conf` (Werte geprüft), Zähler von
  impstats (letzte Übergabe = `processed` stieg, ausgesetzt, Warteschlange, verworfen), Dateien der
  Warteschlange ohne Symlinks, `systemctl is-active rsyslog`. Tests `test_forwarding.py`.
- **Erweiterung `libreworkspace.protokoll`:** `weitergabe.py` bewertet (läuft, hängt, unbekannt, aus);
  Aufgabe `libreworkspace.protokoll.weitergabe` alle 5 Minuten, Ereignis
  `libreworkspace.protokoll.weitergabe_haengt` und Glocke einmal je Hänger; Karte im Abschnitt
  „Sicherheit“ der Gesundheit (Platz `libreworkspace.health.security`), Schwelle unter Server →
  Einstellungen.
- **Erweiterung `libreworkspace.wazuh`:** Verbindungsarten `wazuh` (API: JWT über
  `/security/user/authenticate`, `/agents`, `/syscheck/{id}`, `/syscheck/{id}/last_scan`) und
  `wazuh_indexer` (Alarme aus `wazuh-alerts-*/_search` – die API 4.x hat keine Alarme); eigenes
  CA-Zertifikat (PEM, auch ohne Zeilenumbrüche eingefügt) und Name im Zertifikat (SNI). Karte in der
  Gesundheit, Einstellung (Verbindungen, Agent, Stufen), Aufgabe `libreworkspace.wazuh.alarme` mit Ereignis
  `libreworkspace.wazuh.alarm` und Glocke ab der Meldestufe. Tests mit nachgebauter API und Indexer.
- **Widget „Platten“** (`libreworkspace.disks`, nur Administratoren) im Modul: SMART, RAID, LVM, Punkt in
  der Kopfzeile gelb oder rot.
- **Sicherheit:** eigene Prüfung — Fund: `websuite-host` prüfte Werte mit `grep`, das jede Zeile für sich
  prüft; ein Wert mit Zeilenumbruch kam durch (`--adresse` landete in `cockpit.conf`). Jetzt `valid` mit
  `[[ =~ ]]` und ohne Zeilenumbruch, Test `products/websuite/tests/test_websuite_host.py`.
- **Offen:** die Handtests ([Testen](../../../../websuite/testen.md)); die Wazuh-API und der Indexer sind
  nur nachgebaut getestet, rsyslog nur mit `bash -n` und den Tests von `websuite-host`.
