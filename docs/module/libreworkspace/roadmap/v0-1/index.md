# Libre Workspace 0.1 — die Brücke

**Status:** 🚧 in Arbeit. Lesen und Verwaltung sind gebaut, die Aktionen bisher nur lesend gegen die VM geprüft. Braucht
[Core 1.3](../../../../roadmap/v1-3/index.md): OIDC ✅, Fremdcode im Modul ✅.

| Punkt | Status |
|---|---|
| Erweiterung als eigener Dienst | ✅ (Einrichten von Hand, Paket mit 0.3) |
| Client im Modul-Backend | ✅ |
| Apps, Aufgaben, Zustand, Auslastung lesen | ✅ |
| Aktionen (installieren, entfernen, aktualisieren, neu bauen), Aufgaben abbrechen | ✅ gebaut, schreibend noch nicht gegen die VM geprüft |
| [Verwaltung aus dem Admin-Portal von WebSuite](#verwaltung) | ✅ |
| Kacheln und Widgets | ✅ |
| Fortschritt, Abhängigkeiten, Katalogdaten, nächtliche Updates (aus WebSuite 0.7) | ○ |

## Erweiterung als eigener Dienst

`portal/websuite/` aus dem WebSuite-Repository nach `server/` herauslösen und als eigenen
Dienst starten (gunicorn, eigener Port, nur `localhost`), mit den Einstellungen von Libre
Workspace (`lac.settings`) — **ohne** `portal.conf` oder eine andere Datei von Libre Workspace
zu ändern. Zugang nur per API-Schlüssel für modulstack.app. Beim Start prüfen, ob die Version von
Libre Workspace passt.

✅ **Erledigt** (17. Oktober 2026), ohne die Prüfung der Version (offen):

- Der Code liegt in `modules/libreworkspace/server/websuite/`, übernommen vom Fork-Stand
  `websuite-v0.7.0-beta`. Dazu kommen `settings_service.py` (nur `/api/v2/`, ohne Anmeldung,
  Einrichtung und Marke), `api/modulstack_key.py` (ein eigener Schlüssel, nur sein Hash liegt
  auf dem Server, die API-Schlüssel von Libre Workspace gelten nicht) sowie Startskript und
  systemd-Unit auf `127.0.0.1:11124`.
- Die Erweiterung handelt als Administrator von Libre Workspace. Wer was sieht, entscheidet
  das Modul.
- In der Dev-VM sind 421 + 7 Tests grün. Einrichten:
  [`server/README.md`](../../../../../modules/libreworkspace/server/README.md).

## Client im Modul-Backend

✅ **Erledigt:** `backend/client.py` über den ausgehenden Client des Core,
`MODULSTACK_LW_EXT_URL` und `MODULSTACK_LW_EXT_KEY`.

Das Backend des Moduls spricht mit der Erweiterung über den HTTP-Client des Core
(`core/backend/outbound/`) und reicht nur weiter, was der angemeldete Benutzer darf
(`is_staff` für alles, was Apps verändert). Der Browser sieht die Erweiterung nie.

## Apps, Aktionen, Aufgaben, Zustand

Aus dem WebSuite-Frontend übernommen: Liste installierter Apps und Katalog (`AppList`),
Aktionen mit Bestätigung, Aufgaben-Center mit Abbrechen, App-Zustand; Seiten der App
„Server“.

## Kacheln und Widgets

✅ **Erledigt:** Die App „Server“ (`/libreworkspace`) zeigt Auslastung, installierte Apps mit Zustand und den Katalog. Unter „Aufgaben“ (nur Admins) steht die Warteschlange. Dazu kommen die Widgets „Apps des Servers“ (Kacheln des Portals nach Gruppen, öffnen im Fenster), „App-Zustand“, „Server-Auslastung“ und „Aufgaben“. Getestet ist das gegen eine nachgebaute Erweiterung, gegen den echten Dienst steht der Test noch aus.

Jede App von Libre Workspace als Variante der App-Kachel im Dashboard; Widgets
„App-Zustand“, „Aufgaben“, „Server“ (CPU, RAM, Platte mit der genaueren Rechnung aus WebSuite).

## Aus WebSuite 0.7

Diese Punkte waren für WebSuite 0.7 geplant. Der Fork ist mit 0.7 eingefroren, gebaut werden
sie jetzt hier, in Erweiterung und Modul. Was in 0.7 fertig wurde (Hardware-Prüfung, Aufgaben
abbrechen, Zustand je App, Cache über alle Worker), zieht mit `portal/websuite` nach `server/`.

- **Strukturierter Fortschritt:** Zeilen `##PROGRESS 40 Images laden` im Log einer Aufgabe,
  im Modul als Balken mit dem aktuellen Schritt; Schritte wahlweise im Manifest der App.
- **Abhängigkeiten zwischen Apps:** `depends` und `conflicts` im Manifest („OnlyOffice braucht
  Nextcloud“), vor dem Installieren geprüft und mit klarer Meldung abgelehnt.
- **Bessere Katalogdaten:** echte Namen, Icons und Kategorien statt aus der ID abgeleitet;
  `installed` über `dpkg-query -W -f='${Status}'`; Katalog im Hintergrund vorladen, damit der
  Store nicht 18 Sekunden wartet. Kategorien und Suche selbst: [Store 0.1](../../../store/roadmap/v0-1/index.md).
- **Nächtliche Updates sichtbar:** `update_everything.sh` gehört Libre Workspace und wird nicht
  geändert; der Fehler (lädt `.env` nicht, prüft keine Rückgabewerte, schreibt keine Aufgabe)
  geht als Vorschlag an Upstream. Das Modul zeigt, was das Log hergibt.

## Verwaltung

Das Admin-Portal aus WebSuite unter **Server → Verwaltung** (`/libreworkspace/verwaltung`, nur
für Admins). Es ist so gegliedert wie dort (`ws/admin/structure.ts`):

| Bereich | Was | Aus WebSuite |
|---|---|---|
| Dashboard → Kacheln | Kacheln des Portals anlegen, bearbeiten (mit Symbol), löschen, sortieren, Gruppen | `DashboardTiles`, `TileDialog` |
| Dashboard → Footer | Links und Support aus Libre Workspace in den Desktop übernehmen | ersetzt `FooterSettings` |
| Apps → Installierte Apps | Liste mit Zustand; ein Klick öffnet das App-Fenster | `AppList` |
| Apps → App Center | Katalog, eigene Apps aus Compose oder Git | `AppStore`, `CustomAppDialog` |
| Benutzer, Gruppen, Tags, Backups, Dateien | Link ins Portal von Libre Workspace (`MODULSTACK_LW_PORTAL_URL`) | waren Platzhalter |

**App-Fenster** (Fensterart `libreworkspace.app`, ohne Desktop als Seite
`/libreworkspace/app/<id>`): Es enthält den Bereich „Übersicht“ aus WebSuite, also
Beschreibung, Installieren, Entfernen, Aktualisieren und Neu bauen mit Bestätigung samt
Hardware-Prüfung, den Fortschritt mit Abbrechen und die nächtlichen Updates. Einstellungen,
`.env`, Dateien und Docker kommen mit [0.2](../v0-2/index.md).

**Aufgaben-Center** (Fensterart `libreworkspace.tasks`, als Seite unter „Aufgaben“): mit
Filtern, Protokoll und Abbrechen.

**Wie übernommen:** Client und Komponenten liegen fast unverändert in `frontend/ws/`, geholt
aus dem Git-Stand des Forks. Der Client spricht `/api/libreworkspace/v2/…` an, den Durchgang im
Modul-Backend. Der ist eine Freigabeliste: Lesen von Status, Apps, Zustand und Footer dürfen
alle, alles andere nur Admins, Anmeldung, Einrichtung und Marke nie. Formulare (Symbol einer
Kachel) werden nach der CSRF-Prüfung neu zusammengesetzt. Fenster öffnen über den Vertrag des
Core statt über den Fenster-Manager von WebSuite.

✅ **Geprüft** (17. Oktober 2026) gegen die echte Erweiterung in der Dev-VM, nur lesend: die
Kacheln, der Footer (übernommen in den Desktop der Testinstanz), der echte Katalog im App
Center, das App-Fenster für „Jitsi Meet“ und die 30 Aufgaben samt Protokoll. Installiert oder
geändert wurde in Libre Workspace nichts. Das schreibende Prüfen steht noch aus.
