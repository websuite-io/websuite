# Server 0.1.3: Gesundheit

**Status:** ✅ fertig am 27.10.2026 (gewünscht am selben Tag). **Braucht Core:** 1.3 (Ereignisse,
Zeitpläne, frische Anmeldung). **Braucht die Erweiterung auf dem Server:** neue Endpunkte unter
`/api/v2/health/` — die Erweiterung auf dem Server muss mit aktualisiert werden
([`server/README.md`](../../../../../modules/libreworkspace/server/README.md)).

## Neu in dieser Version

- **Neu:** **Gesundheit des Servers:** Unter Server → Gesundheit siehst du alle Apps mit ihren Diensten – eine App aus vier Containern ist eine Zeile, aufklappbar zu den vier Teilen –, dazu die Dienste des Systems.
- **Neu:** **Werte des Servers:** Arbeitsspeicher, Swap, jede Platte mit Balken, Last, Laufzeit und ob ein Neustart nötig ist; gelb ab 85 %, rot ab 95 %.
- **Neu:** **Prüfen auf Knopfdruck:** „Prüfen“ an einer App zeigt je Dienst grüne und rote Punkte (läuft, Health-Check, Exit-Code, Neustarts, Ports, Platz, Adresse erreichbar) und die letzten 20 Zeilen Log.
- **Neu:** **Bericht und Prompt:** Den Bericht lädst du als Datei herunter; der Prompt für eine KI fragt nach Ursache und Reparatur und wird nur kopiert. Passwörter und Schlüssel in den Logs sind geschwärzt.
- **Neu:** **Ausfälle mit Dauer:** Jeder Ausfall einer App oder eines Dienstes steht mit Beginn und Dauer in einer Liste, dazu die Verfügbarkeit je App über 24 Stunden, 7, 30 und 90 Tage.
- **Neu:** **Uptime Kuma:** Unter Server → Einstellungen verbindest du Uptime Kuma; seine Monitore erscheinen bei den Apps, ihre Ausfälle in derselben Liste.
- **Geändert:** **Widgets:** Das Widget „Gesundheit“ nennt gestörte Apps und Dienste mit Namen, das Widget „Server“ zeigt alle Platten.

### Backend

- **Neu:** **Blick jede Minute:** Der Zustand wird jede Minute abgefragt (einstellbar bis 15 Minuten); Ausfälle melden die Ereignisse `libreworkspace.outage.started` und `.ended` für Automationen.
- **Neu:** **Neue Endpunkte auf dem Server:** Die Erweiterung auf dem Server kennt `/api/v2/health/overview/` und `/api/v2/health/apps/<id>/check/`; sie muss aktualisiert werden.
- **Neu:** **Ausfälle in der Sicherung:** Die Ausfälle kommen in die Sicherung und werden nach 400 Tagen aufgeräumt.

Ein Bereich **Gesundheit** in der App „Server“: alle Apps mit ihren Diensten, der Zustand des
Servers, eine Prüfung je App auf Knopfdruck und eine Liste aller Ausfälle mit Dauer und
Verfügbarkeit.

## Heute

- Die Erweiterung auf dem Server erkennt schon, welche Container und systemd-Dienste zu einer App
  gehören (`app_health.py`): Container über die Compose-Kennung, sonst über den Namen, native
  Apps über ihre Units. Eine App aus vier Containern ist so eine App mit vier Teilen.
- Das Modul schaut alle 5 Minuten nach und schreibt Wechsel als Ereignis
  `libreworkspace.app.health_changed` (`backend/health.py`). Das Widget „Gesundheit“ zeigt
  „alle laufen“ oder die Zahl der Probleme.
- Freier Speicher und freie Platte kennt die Erweiterung nur für die Prüfung vor einer
  Installation (`hardware.py`).

## Ziel

| Teil | Was |
|---|---|
| **Übersicht** | Seite „Gesundheit“ im Server: je App eine Zeile mit Status-Punkt (grün, gelb, rot, grau), aufklappbar zu ihren Teilen (Container, Unit) mit Zustand, Health-Check, Neustarts, Laufzeit. Dazu Dienste des Systems ohne App (Datenbank-Server, Caddy, Samba …). Ein Ausfall eines Teils macht die App gelb oder rot. |
| **Server** | RAM (frei, belegt, Swap), Platten je Einhängepunkt, Last (1/5/15 min, Kerne), Laufzeit seit dem Start, ausstehende Updates und Neustart nötig, soweit lesbar. Warnschwellen (Voreinstellung 85 % / 95 %) färben die Punkte. |
| **Prüfung je App** | Knopf „Prüfen“ an der App. Erst dann fragt das Modul die Einzelheiten ab: je Teil Zustand, Health-Check mit letzter Ausgabe, Exit-Code, Neustarts, Abbild und Alter, belegter Platz der Volumes, offene Ports, Erreichbarkeit der Adresse der App, die **letzten 20 Zeilen Log** je Teil (Container-Log oder Journal). Jede Prüfung ein grüner oder roter Punkt. |
| **Bericht** | „Bericht herunterladen“ (Markdown): App, Zeit, Server, alle Prüfungen, Logs, letzte Ausfälle. Dazu ein fertiger **Prompt für eine KI** zum Kopieren: was ausgefallen ist, was die Prüfungen sagen, die Logs, die Frage nach Ursache und Reparatur. Geheimnisse sind vorher geschwärzt. |
| **Ausfälle** | Jeder Wechsel eines Teils oder einer App nach „gestört“ oder „aus“ öffnet einen Ausfall, die Rückkehr schließt ihn. Tabelle mit App, Teil, Beginn, Ende, Dauer, Zustand. Daraus je App: Verfügbarkeit in % (24 h, 7, 30, 90 Tage), Zahl der Ausfälle, längster und mittlerer Ausfall. Abstand der Blicke einstellbar (1–15 min, Voreinstellung 1 min); die Genauigkeit der Dauer ist dieser Abstand. |
| **Dashboard** | Das Widget „Gesundheit“ zeigt rote Apps und Teile mit Namen, dazu ein Widget „Server“ mit RAM und Platten. Laufende Ausfälle als Ereignis `libreworkspace.outage.started` / `.ended` — Automationen können daraus eine Mail machen. |
| **Uptime Kuma** | Erweiterung `libreworkspace.uptimekuma`: Verbindung zu Uptime Kuma (Adresse, API-Schlüssel), liest die Monitore über `/metrics`, zeigt sie in der Übersicht neben den Apps (zuordenbar zu einer App) und übernimmt ihre Ausfälle in die Liste. Nur lesend. |

## Sicherheit

- Logs und Bericht können Geheimnisse enthalten: nur Administratoren, nur mit Sitzung (nicht mit
  API-Schlüssel), Logs und Bericht mit frischer Anmeldung. Bekannte Muster (Passwörter, Token,
  `Authorization`, Schlüssel in URLs, private Schlüssel) werden in der Erweiterung geschwärzt,
  bevor sie den Server verlassen.
- Die Erweiterung liefert Logs nur für Teile einer bekannten App, nie für einen frei
  angegebenen Container oder eine Unit; höchstens 200 Zeilen, Voreinstellung 20.
- Der Prompt wird nur angezeigt und kopiert, nicht von selbst an eine KI geschickt.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Erweiterung: `/api/v2/health/overview` (Apps mit Teilen, Systemdienste, Server-Werte) und `/api/v2/health/apps/<id>/check` (Prüfungen, Logs, geschwärzt), Tests | 1½ Tage | ✅ |
| Modul: Blick jede Minute, Tabelle der Ausfälle je App und Teil, Verfügbarkeit, Ereignisse, Sicherung | 1 Tag | ✅ |
| Oberfläche: Seite „Gesundheit“ mit Übersicht, Server, Prüfung, Bericht, Prompt, Ausfällen; Widgets | 1½ Tage | ✅ |
| Erweiterung `libreworkspace.uptimekuma` | 1 Tag | ✅ |
| Später: Quelle „Docker“ ohne Libre Workspace (lesender Socket-Proxy) für die WebSuite im Docker-Betrieb | 1 Tag | ○ |

Erledigt: 27.10.2026.

- **Erweiterung auf dem Server:** `health_detail.py` (Teile je App aus einem `docker ps`, einem
  `docker inspect` und einem `systemctl show`; Prüfungen und Logs nur für Teile einer installierten
  App, ohne Shell, mit Frist), `server_health.py` (`/proc/meminfo`, `/proc/mounts` nur echte
  Dateisysteme, `/proc/loadavg`, `/proc/uptime`, `/var/run/reboot-required`), `redact.py`
  (Passwort=, Token, `Authorization`/Bearer, `user:pass@` in Adressen, private Schlüssel auch
  angeschnitten, JWT, lange Hex- und Base64-Folgen), `views_health.py` (nur Administratoren). Tests
  `tests/test_health_detail.py` mit gemocktem docker, systemctl und journalctl.
- **Modul:** Tabelle `libreworkspace_outage` (`outages.py`): öffnen, verschärfen, schließen, nach
  einem Neustart nicht doppelt (offen ist, was in der Tabelle offen ist); „unbekannt“ und eine
  nicht antwortende Quelle ändern nichts. Verfügbarkeit nur aus Ausfällen der App selbst. Blick
  einstellbar (`DATA_DIR/libreworkspace-health-settings.json`); eine Erweiterung von vor 0.1.3 (404)
  wird wie bisher über `apps/health/` gefragt. Bericht und Prompt in `report.py` (deutsch und
  englisch, ein zweites Mal geschwärzt), Bericht als `text/markdown` mit `Content-Disposition:
  attachment` und `sandbox`.
- **Sicherheit:** `/api/libreworkspace/health` steht in `MUST_NEED_SESSION` des Produkts, der
  Bericht in `DOWNLOADS`; Prüfung und Bericht verlangen Administrator und frische Anmeldung.
- **Uptime Kuma:** `modules/libreworkspace/extensions/uptimekuma/` meldet sich über
  `register_monitor_source` (`public/`) an; Einstellung in `DATA_DIR/libreworkspace-uptimekuma.json`
  (Schlüssel nur schreibbar, `http://` nur auf 127.0.0.1). Test, dass abgeschaltet weder Router noch
  Abruf laufen und offene Ausfälle der Monitore schließen.
- **Offen:** die Quelle „Docker“ ohne Libre Workspace (letzte Zeile der Tabelle).
