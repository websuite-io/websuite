# Libre Workspace

**Aktuelle Version:** v0.1.5 (Beta)

**Status:** 🚧 Version 0.1 in Arbeit · **Art:** App („Server“, `/libreworkspace`) · Code: [`modules/libreworkspace/`](../../../modules/libreworkspace/) · Plan:
[WebSuite zusammenführen](../../roadmap/v1-3/websuite.md)

Die Verbindung zu einem Server mit **Libre Workspace**: Apps installieren und betreiben,
Aufgaben verfolgen, den Server einrichten, Benutzer und Backups verwalten. Damit wird aus
modulstack.app und Libre Workspace das Produkt **WebSuite**. Alles, was heute im
WebSuite-Frontend dafür steht, zieht hierher.

**Libre Workspace selbst wird nicht verändert.** Das Modul hat zwei Hälften:

| Hälfte | Wo | Was |
|---|---|---|
| Oberfläche und Brücke | `frontend/`, `backend/` — wie jedes Modul | Seiten, Fenster, Widgets; das Backend spricht mit der Erweiterung, Server zu Server |
| LW-Erweiterung | `server/` | eigener Dienst **neben** dem Portal von Libre Workspace, mit dessen Bibliotheken; `/api/v2` aus dem heutigen `portal/websuite`; eigenes Debian-Paket. Läuft nicht in modulstack.app. |

![WebSuite = modulstack.app + Libre Workspace](../../roadmap/v1-3/diagrams/1-zwei-teile.drawio.svg)

## Was dazugehört

- **Apps:** installierte Apps und Katalog, installieren, entfernen, neu bauen, aktualisieren,
  eigene Apps aus Compose oder Git — auch als Quelle im [Store](../store/index.md)
- **App-Fenster** mit Erweiterungen: `env` (`.env`-Editor), `files` (Dateien mit Monaco),
  `docker`, `plugin-bridge` (Einstellungsseiten der Apps in einem abgeschotteten Rahmen)
- **Aufgaben:** die Warteschlange von Libre Workspace, mit Abbrechen. Neben „Support“ in der
  Kopfzeile ein unauffälliges Symbol (nur Administratoren): laufen Aufgaben, ein drehender Ring
  und die Zahl, ein roter Punkt nach einem Fehler in der letzten Stunde; ein Klick zeigt die
  laufenden und letzten, „Alle Aufgaben“ öffnet das Task Center als Fenster.
- **Warteschlange prüfen:** Libre Workspace führt Aufgaben nur aus, wenn der Server eingerichtet
  ist (`LINUX_ARBEITSPLATZ_CONFIGURED=True`) und `libre-workspace-service` läuft. Die
  Erweiterung prüft das vor jedem Auftrag (`queue_health.py`, 409 `queue_unavailable`), meldet
  es unter `/status/` (`tasks`) und markiert eine Aufgabe, die über zwei Minuten wartet, während
  nichts läuft, als `stalled`.
- **Widgets** für das [Dashboard](../dashboard/index.md): „Gesundheit“ (rote Apps und ihre gestörten Teile mit Namen), Aufgaben, „Server“ (CPU, RAM, alle Platten), „Platten“ (seit 0.1.5, nur Administratoren: SMART, RAID, LVM – gelb oder rot, wenn eine Platte auffällig wird).
- **Gesundheit** (seit 0.1.3, Server → Gesundheit, `/libreworkspace/gesundheit`):
  - **Server:** RAM, Swap und jede echte Platte mit Balken, Last (1/5/15 min) gemessen an den
    Kernen, Laufzeit, Neustart nötig und ausstehende Updates. Gelb ab 85 %, rot ab 95 %.
  - **Apps:** je App ein Status-Punkt, aufklappbar zu ihren Teilen — Container (aus der Compose-Datei
    oder dem Namen) und systemd-Units — mit Health-Check, Neustarts und „seit“. Darunter die
    Dienste des Systems ohne App (Docker, Caddy, Samba …) und die Monitore aus Uptime Kuma.
  - **Prüfen** je App (nur Administratoren, frische Anmeldung): je Teil Läuft, Health-Check mit
    letzter Ausgabe, Exit-Code, Neustarts, Abbild, Ports, Platz der Volumes, Erreichbarkeit der
    Adresse, dazu die letzten 20 Zeilen Log. Geheimnisse sind auf dem Server geschwärzt.
    **Bericht herunterladen** (Markdown) und **Prompt kopieren** für eine KI — der Prompt geht nie
    von selbst an eine KI.
  - **Ausfälle:** Der Blick (Voreinstellung jede Minute, einstellbar 1–15) öffnet einen Ausfall,
    sobald eine App gestört oder aus ist oder ein Teil nicht läuft, und schließt ihn bei der
    Rückkehr. Daraus je App die Verfügbarkeit in 24 h, 7, 30 und 90 Tagen, Zahl, längster und
    mittlerer Ausfall. Ereignisse `libreworkspace.outage.started` und `.ended` für Automationen;
    in der Sicherung; nach 400 Tagen aufgeräumt. Tabelle `libreworkspace_outage`.
  - Endpunkte: `GET /api/libreworkspace/health` (Übersicht), `…/health/outages`,
    `PUT …/health/settings`, `GET …/health/apps/<id>/check` und `…/report` — nur mit Sitzung, nie
    mit API-Schlüssel. Auf dem Server: `/api/v2/health/overview/` und
    `/api/v2/health/apps/<id>/check/?lines=20` (höchstens 200).
  - **Seit 0.1.5 (nur Administratoren):** **Verlauf** aus PCP (CPU, RAM, Last, Platte, Netz über
    1 h, 24 h, 7 Tage — ohne PCP der Hinweis „Mit Cockpit und PCP gibt es Verläufe“), **Platten**
    (SMART je Platte mit Temperatur, Betriebsstunden, Abnutzung und auffälligen Werten; RAID aus
    `/proc/mdstat`, LVM), **Dienste und Timer** (fehlgeschlagene Units, Timer mit letztem und nächstem
    Lauf), **Updates** (ausstehende Pakete, Sicherheitsupdates zuerst). Alles nur lesend, von der
    Erweiterung auf dem Server (`/api/v2/health/system/`, `/api/v2/health/history/?range=`), im Modul
    `GET /api/libreworkspace/health/system` und `…/health/history`. An den Abschnitten der Platz
    `libreworkspace.health.cockpit` (Sprung nach Cockpit).
  - **Sicherheit** (seit 0.1.5, nur Administratoren): ein Platz für Erweiterungen
    (`libreworkspace.health.security`) — die Weitergabe der Protokolle (Erweiterung Protokoll) und
    Wazuh. Ohne eine davon gibt es den Abschnitt nicht.
- **Erweiterung Cockpit** (`libreworkspace.cockpit`, seit 0.1.5): Seite **Terminal** (Server →
  Terminal) mit Status-Punkt und Sprüngen nach Cockpit (Terminal, Dienste, Logs, Speicher, Verlauf)
  im eigenen Tab; „In Cockpit öffnen“ an den Abschnitten der Gesundheit; die Adresse unter Server →
  Einstellungen (nur `https://`, frische Anmeldung, `DATA_DIR/libreworkspace-cockpit.json`). Keine
  Zugangsdaten in der WebSuite, kein Einbetten (Cockpit erlaubt Rahmen nur vom selben Ursprung). Ob
  Cockpit läuft, sagt die Erweiterung auf dem Server (`/api/v2/health/cockpit/`). Eingerichtet mit
  `websuite-host cockpit` ([Docker-README](../../../products/websuite/docker/README.md)).
- **Erweiterung Protokoll** (`libreworkspace.protokoll`, seit 0.1.5): Seite **Protokoll** (Server →
  Protokoll) mit Anmeldungen (SSH, Cockpit), Befehlen (auditd: angemeldet, Dienst, Container) und
  sudo-Sitzungen mit Wiedergabe als Text; Filter nach Benutzer, Zeitraum und Art; Export als CSV.
  Nur Administratoren, nur mit Sitzung, jeder Abruf mit frischer Anmeldung; geschwärzt auf dem
  Server. Eingerichtet mit `websuite-host protokoll`. root kann die Protokolle auf dem Server löschen
  — darum die **Weitergabe an einen anderen Server** (Stufe 4): `websuite-host protokoll --weiterleiten`
  (rsyslog mit TLS und Puffer auf der Platte, nur auf dem Server einzurichten). Die Gesundheit zeigt
  unter Sicherheit Ziel, letzte Übergabe, wartende Meldungen und Puffer (`GET
  /api/libreworkspace/protokoll/weitergabe`, auf dem Server `/api/v2/protocol/forwarding/`). Hängt sie
  länger als die Schwelle (Vorgabe 15 Minuten, Server → Einstellungen, frisch angemeldet), wird der
  Punkt rot; die Aufgabe `libreworkspace.protokoll.weitergabe` (alle 5 Minuten) meldet einmal je Hänger
  das Ereignis `libreworkspace.protokoll.weitergabe_haengt` und schreibt den Administratoren in die
  Glocke. Anleitung: [Docker-README](../../../products/websuite/docker/README.md#protokolle-auf-einem-anderen-server).
- **Erweiterung Wazuh** (`libreworkspace.wazuh`, seit 0.1.5): liest Wazuh auf einem anderen Server,
  nur lesend. Zwei Verbindungen des Core: **Wazuh-API** (Art `wazuh`: Agent dieses Servers, zuletzt
  geänderte Dateien und letzter Durchlauf der Dateiintegrität) und **Wazuh-Indexer** (Art
  `wazuh_indexer`: die Alarme — die API von Wazuh 4 liefert keine). Anmeldung mit Benutzer und
  Passwort oder Token, TLS immer geprüft, optional gegen ein eigenes CA-Zertifikat und mit eigenem
  Namen im Zertifikat. Server → Einstellungen → Wazuh: Verbindungen, Agent, Alarme ab Stufe (Vorgabe
  7), Melden ab Stufe (Vorgabe 12; `DATA_DIR/libreworkspace-wazuh.json`, frisch angemeldet). In der
  Gesundheit unter Sicherheit Agent, Alarme der letzten 24 Stunden und geänderte Dateien
  (`GET /api/libreworkspace/wazuh/overview`, eine Minute zwischengespeichert). Die Aufgabe
  `libreworkspace.wazuh.alarme` (alle 5 Minuten, nur mit Indexer) meldet neue Alarme ab der
  Meldestufe als Ereignis `libreworkspace.wazuh.alarm` und in der Glocke der Administratoren.
  Empfohlen: eigene Benutzer mit Leserolle. Aus heißt aus: Router, Verbindungsarten, Aufgabe und
  Ereignis verschwinden.
- **Erweiterung Uptime Kuma** (`libreworkspace.uptimekuma`, Server → Einstellungen): Adresse und
  API-Schlüssel von Uptime Kuma, liest die Monitore über `/metrics` (nur lesend), ordnet jeden
  einer App zu; ihre Ausfälle stehen in derselben Liste (Teil „Monitor: …“, ohne App unter
  „Uptime Kuma“). Aus heißt aus: abgeschaltet fragt niemand mehr bei Uptime Kuma an.
- **Apps des Servers als Apps des Systems:** Das Modul meldet die Kacheln des Portals (nach
  Gruppen, mit dem Zustand der App und ihrer Kennung `app_id`, etwa `n8n`) über `register_app_source` an den Core
  ([Apps](../../roadmap/v1-3/apps.md)). Damit stehen sie im App-Menü und im Dashboard in den
  Widgets „App“ („App: Nextcloud“) und „Apps“ — dieselben Kacheln wie für die Module, im
  [Desktop](../desktop/index.md)-Fenster oder im Tab. Die früheren Widgets „Server-App“ und
  „Apps des Servers“ zieht das Dashboard beim Laden dorthin um (`widgetMoves`).
- **Einrichtungs-Assistent:** öffentliche Seite, solange der Server unkonfiguriert ist
- **Verwaltung:** Benutzer, Gruppen, Backups
  - **Benutzer und Gruppen** (Samba AD von Libre Workspace) unter Server → Verwaltung: anlegen,
    bearbeiten, aktivieren und deaktivieren, Passwort setzen, löschen, Gruppen und Mitglieder.
    Die Erweiterung nutzt dafür `idm.ldap` von Libre Workspace (`views_idm.py`, `/api/v2/users/`,
    `/api/v2/groups/`); die Apps (Nextcloud …) erfahren es über die Signale von Libre Workspace
    wie aus dem alten Portal.
  - Geschützt: `Administrator` und Systembenutzer (nicht löschen, nicht abschalten, kein
    Passwort), Systemgruppen (unsichtbar), Administratoren-Gruppen (Mitglieder nur über den
    Schalter „Administrator“ am Benutzer).

**Einrichten in modulstack.app:**

- **In der Oberfläche** (seit 0.1.2):
  - Bei der Einrichtung fragt der Schritt „Libre Workspace" nach *mit* oder *ohne*. *Ohne*
    schaltet die App „Server" ab, unter Einstellungen → Module lässt sie sich wieder
    einschalten. *Mit* trägt die Adresse der Erweiterung, den Schlüssel und das Portal ein
    und prüft die Verbindung.
  - Dasselbe Formular zeigt die App „Server" Administratoren, solange keine Verbindung steht.
  - Gespeichert wird in `DATA_DIR/libreworkspace.json` (`backend/connection.py`). Der
    Schlüssel lässt sich nur schreiben, nicht lesen.
  - Endpunkte: `GET`/`PUT /api/libreworkspace/connection`, `POST …/connection/test`.
- **Über die Umgebung**, wie bisher:
  - `MODULSTACK_LW_EXT_URL` (Vorgabe `http://127.0.0.1:11124`);
  - `MODULSTACK_LW_EXT_KEY`;
  - für die Links ins alte Portal `MODULSTACK_LW_PORTAL_URL`.

  Was in der Datei steht, geht vor.

Die Erweiterung selbst: [`server/README.md`](../../../modules/libreworkspace/server/README.md).

Mehrere Libre-Workspace-Server verbinden: geplant in [0.5](roadmap/v0-5/index.md).

Was geplant ist: [Roadmap](roadmap/index.md).
