# Demo auf dem eigenen Server

**Status:** 🚧 in Arbeit. Gewünscht am 20.10.2026, Ziel: 21.10.2026.

Eine Demo der WebSuite auf einem echten Server mit Libre Workspace: anmelden über Libre Workspace,
Tickets mit [Frappe Helpdesk](../../module/tickets/roadmap/v0-3/index.md#frappe-helpdesk-als-quelle),
CRM mit [Frappe CRM](../../module/crm/roadmap/v0-6/index.md), Kunden-Portal.

## Was der Probelauf gezeigt hat

Probelauf am 20.10.2026 auf der OrbStack-Maschine `ms-lw-test` (amd64, 8 GB geteilt).
Gelernt:

| Problem | Folge | Abhilfe |
|---|---|---|
| Frappe-Image auf dem Server bauen (`docker compose up --build`) | Die Oberflächen von Helpdesk und CRM sprengen den Speicher, der Kernel beendet Caddy und andere Dienste, Docker hängt danach | Image einmal bauen und aus der Registry laden |
| `install.sh` ersetzt erst den Code und baut dann (`npm ci`) | Scheitert der Bau am Speicher, liegt neuer Code ohne passende Oberfläche da | erst daneben bauen, dann tauschen |
| Caddy mit eigener Zertifizierungsstelle (`tls internal`) | Die Anmeldung über Libre Workspace scheitert am Zertifikat, solange `MODULSTACK_OIDC_CA_BUNDLE` fehlt | den Zertifikaten des Systems vertrauen; mit echter Domain und echtem Zertifikat fällt es weg |
| Erweiterung von Libre Workspace fehlte | Keine Verbindung im Modul Server, kein „Eigene App“ | `setup-modulstack` richtet sie mit ein |
| Neuer Port (23818) | von aussen gesperrt (ufw) | Freigabe beim Einrichten |
| Einstellungen der Tickets nur über das Zahnrad | Helpdesk schwer zu finden | Seitenleiste wie im CRM |

## Aufgaben im Betrieb

| Aufgabe | Status |
|---|---|
| Server bereitstellen: Libre Workspace mit echter Domain und HTTPS, mindestens 8 GB RAM (besser 16 GB) | ○ |
| Zugang für die Einrichtung: SSH oder die Befehle selbst ausführen | ○ |
| Repository `websuite-io/websuite-frappe` auf Forgejo anlegen; Zugang zur Registry für das Image | ○ |
| Freigabe, den Stand von `modulstack` und `modulstack-frappe` auf Forgejo zu pushen | ○ |
| Demo durchklicken und abnehmen | ○ |

## Aufgaben in der Entwicklung

| Aufgabe | Status |
|---|---|
| `install.sh` und `update.sh`: erst bauen (daneben), dann den Code tauschen; scheitert der Bau, bleibt der alte Stand; `--prebuilt` für wenig Speicher; Caddy über seine Schnittstelle neu laden (auf Libre Workspace läuft `caddy-api`) | ✅ auf `ms-lw-test` geprüft |
| Anmeldung über Libre Workspace und Verbindungen vertrauen den Zertifikaten des Systems, ohne `MODULSTACK_OIDC_CA_BUNDLE`; ein Zertifikatsfehler heisst so | ✅ |
| `modulstack-frappe`: Compose lädt das fertige Image (`FRAPPE_IMAGE`), gebaut wird nur noch mit `compose.build.yaml` oder `bauen.sh`; Image für amd64 in die Registry | 🚧 umgestellt ✅, Image gebaut und benannt ✅, Hochladen wartet auf die Registry |
| Tickets mit Seitenleiste (Tickets, Einstellungen), damit der Helpdesk zu finden ist | ✅ |
| **Beta-Paket** zum Weitergeben ohne Zugang zum Repository: eine Datei `websuite-beta-<datum>.tar.gz` mit Git-Bundle, fertig gebauter Oberfläche und Doku, `installieren.sh` (ruft `setup-modulstack` mit `--prebuilt`) und LIESMICH mit Beta-Hinweis; geteilt z. B. als Nextcloud-Link (entschieden am 20.10.2026) | ○ |
| `./prod.sh update` (Beta auf dem Mac) wie `install.sh`: vorher den Datenordner sichern, daneben bauen, erst dann tauschen; bei einem Fehler zurück | ○ |
| `setup-modulstack` als ein Befehl für einen bestehenden Libre-Workspace-Server: installiert auch die LW-Erweiterung (heute von Hand, siehe `server/README.md`) und reicht `--prebuilt` an `install.sh` durch | ○ |
| Einrichtung auf dem Server: `setup-modulstack`, Frappe aus dem Image, Caddy und Firewall, API-Schlüssel, Verbindungen für Helpdesk und Frappe CRM | ○ |
| Demo-Daten: Organisationen, ein Konto im Kunden-Portal, Tickets | ○ |
| Durchlauf: Ticket im Portal → Helpdesk → Antwort zurück → „Im Helpdesk öffnen“ | ○ |

## Ablauf am Tag der Demo

1. modulstack.app mit `setup-modulstack` installieren (modulstack.app, DNS, OIDC-Client, Erweiterung
   von Libre Workspace, Schlüssel).
2. Frappe aus dem fertigen Image starten, Caddy-Eintrag `frappe.<domain>`, Firewall.
3. In Frappe den API-Schlüssel erzeugen; in der WebSuite die Verbindung `frappe` anlegen, unter
   Tickets → Einstellungen den Helpdesk und unter CRM → Einstellungen Frappe CRM wählen.
4. Demo-Daten anlegen, einmal komplett durchklicken.
