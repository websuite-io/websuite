# Sicherungen in der WebSuite

**Status:** ✅ gebaut am 20.10.2026 (Beta 6), Suche über mehrere Tage offen. Gewünscht am 20.10.2026. Teil von [Libre Workspace 0.4](index.md),
braucht Core 1.3.

Die Borg-Sicherung von Libre Workspace läuft jede Nacht. Wer etwas daraus braucht, muss heute
ins Portal (unübersichtlich) oder ins Terminal (`borg list`, `borg mount`). Unter
**Server → Sicherungen** soll das ohne beides gehen: sehen, ob die Sicherung läuft, darin suchen,
Dateien herunterladen und an ihren Ort zurückholen.

## Wer darf das

**Entschieden am 20.10.2026: nur Administratoren.** Die Sicherung enthält den ganzen Server: die
Dateien aller Benutzer in der Nextcloud, Mails, Passwortdateien, Schlüssel.

- Die Seite und jeder Endpunkt prüfen `is_staff` auf dem Server, nicht nur in der Oberfläche.
- Vor dem Öffnen eines Archivs noch einmal das Passwort (oder die Anmeldung über Libre
  Workspace), gültig für 15 Minuten.
- Jeder Zugriff wird protokolliert: wer, wann, welches Archiv, welche Datei heruntergeladen oder
  zurückgeholt. Das Protokoll sehen nur Administratoren.
- Später vielleicht: normale Benutzer holen nur ihre eigenen Nextcloud-Dateien zurück — eigener
  Schritt, nicht Teil dieses Plans.

## Was die Seite kann

| Teil | Was |
|---|---|
| **Übersicht** | letzte Läufe mit Status, Fehler im Klartext (aus `history/borg_errors_*.log`), Größe auf dem Ziel, nächster Lauf, Knopf „Jetzt sichern“ |
| **Archive** | Liste nach Datum, je Nacht `…-system` und `…-data`, mit Größe |
| **Durchsuchen** | ein Archiv öffnen und durch die Ordner gehen wie im Dateimanager (Liste mit `ui/attachment`) |
| **Suchen** | Dateiname in einem Archiv oder über die letzten Tage, mit Fortschritt; Treffer mit Datum und Pfad |
| **Herunterladen** | eine Datei direkt, einen Ordner als ZIP — gestreamt, auch große Videos |
| **Zurückholen** | an den alten Ort (mit Rückfrage, wenn dort schon etwas liegt) oder daneben als `…-wiederhergestellt`; liegt die Datei in der Nextcloud, danach `occ files:scan` für den Pfad, damit sie dort erscheint |

## Wie

- **Erweiterung** (`server/websuite/api/views_backup.py`, läuft als root): Endpunkte für Status,
  Archive, Ordnerinhalt, Suche, Datei, Zurückholen, „Jetzt sichern“ (über die Warteschlange von
  Libre Workspace, wie der Knopf im Portal). Die Zugangsdaten liest sie aus
  `/etc/libre-workspace/libre-workspace.conf`, sie verlassen den Server nie.
- **Einhängen nach Bedarf:** ein Archiv wird mit `borg mount` unter einem eigenen Ordner
  eingehängt, wenn es geöffnet wird, und nach 10 Minuten ohne Zugriff wieder ausgehängt.
  Solange etwas eingehängt ist, ist das Repository gesperrt — die nächtliche Sicherung hängt
  vorher ohnehin alles aus (`stop_services.sh` ruft `umount_backups.sh`), um 01:55 räumt die
  Erweiterung zusätzlich selbst auf.
- **Pfade:** nur innerhalb des eingehängten Archivs, `..` und Verweise nach außen abgelehnt.
  Zurückholen schreibt nur unter `/data`, `/home`, `/var/www`, `/var/lib` und nur nach Rückfrage.
- **Große Dateien** laufen gestreamt durch Erweiterung und WebSuite, ohne Zwischenkopie.
- **Lange Aufgaben** (Suche über viele Tage, Zurückholen großer Ordner) als Aufgabe in der
  Warteschlange, Fortschritt in der Seite, Meldung als Toast.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Übersicht: Läufe, Fehler, Ziel, Zeit, Verschlüsselung, „Jetzt sichern“ (Größe auf dem Ziel noch nicht) | ½ Tag | ✅ |
| Archive und Durchsuchen, Einhängen nach Bedarf mit Aushängen | 1 Tag | ✅ |
| Herunterladen (Datei, Ordner als ZIP), gestreamt | ½ Tag | ✅ |
| Suchen in einem Archiv ✅; über mehrere Archive | ½ Tag | 🚧 |
| Zurückholen an den alten Ort oder daneben, Nextcloud neu einlesen | 1 Tag | ✅ |
| Nur Administratoren, Passwort vor dem Öffnen, Protokoll der Zugriffe | ½ Tag | ✅ |
| Test-Repository auf der Testmaschine, Tests mit nachgebautem Borg, Bildschirmfotos, Doku | ½–1 Tag | ✅ |

Erledigt (20.10.2026):

- **Erweiterung** `server/websuite/api/backup.py` und `views_backup.py` (`/api/v2/backups/…`):
  Einstellungen über die Shell gelesen wie in `do_backup.sh` (ein `$` in der Passphrase bleibt
  richtig), das ganze Repository mit `borg mount -o ro` unter
  `/run/libre-workspace-modulstack/backup/repo`, Suche mit `borg list` ohne Einhängen, Ordner als
  ZIP gestreamt, Zurückholen mit `cp -a` im Hintergrund (Besitzer bleiben), danach
  `occ files:scan` für Dateien der Nextcloud. Zurückholen nur unter `/data`, `/home`, `/var/www`,
  `/var/lib`, `/srv`, `/opt`. 15 Tests (`tests/test_backup.py`).
- **Aushängen:** Timer `libreworkspace-modulstack-backups-cleanup.timer` (alle 5 Minuten, nach 10
  Minuten ohne Zugriff) und `--now` im Abschnitt der WebSuite in `stop_additional_services.sh`,
  vor jeder nächtlichen Sicherung.
- **Modul Server** `backend/backups.py` (`/api/libreworkspace/backups/…`): Administrator, frische
  Anmeldung (Core: `accounts/reauth.py`), Protokoll `BackupAccess`, Downloads durchgereicht
  (`outbound.stream`). Seite `frontend/components/Backups.svelte` unter Server → Verwaltung →
  Backups.
- **gunicorn mit Threads** (WebSuite und Erweiterung): ein Download länger als 120 Sekunden würde
  sonst abgebrochen.
- Auf `ms-lw-test` mit einem echten, verschlüsselten Repository durchgespielt: öffnen, Ordner,
  suchen, herunterladen (3 MB), zurückholen an den alten Ort und daneben, `/etc` abgelehnt,
  erneut anmelden mit falschem und richtigem Passwort, aushängen.

**Fertig, wenn** ein Administrator ein gelöschtes Video aus der Nextcloud von vorgestern findet,
herunterlädt oder zurückholt und es danach wieder in der Nextcloud sieht — ohne Terminal und
ohne Portal, und ein normaler Benutzer die Seite gar nicht erst sieht.

## Offen

- **Virtuelle Maschinen** (Proxmox unter `/data/proxmox`): werden im laufenden Betrieb kopiert
  und sind darum aus der Sicherung womöglich nicht startbar. Entweder vorher mit `vzdump` sauber
  sichern oder aus der Sicherung nehmen — hängt davon ab, was darin läuft.
