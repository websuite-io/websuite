# Speicherorte und Dienste verschieben

**Status:** ○ geplant (31.10.2026). Teil von [Libre Workspace 0.8](index.md), braucht Core 1.3.
Gewünscht aus Erfahrungen im Betrieb; Vorlage ist das erprobte Skript `datamove`.

Ein Server hat oft mehrere Speicher: eine schnelle lokale SSD und ein langsames Netzlaufwerk
(Storage Box). Welcher Dienst wohin gehört, entscheidet über Tempo und Ausfallsicherheit.
Heute heißt Verschieben: Terminal, rsync, Mounts, `fstab`, Container von Hand stoppen. Unter
**Server → Speicher** soll das ein Knopf werden: Ziel wählen, Fortschritt sehen, fertig – und
jederzeit zurück.

## Erfahrungen aus dem Betrieb

- Datenbanken und Dienste mit vielen kleinen Zugriffen gehören auf die schnelle SSD, nie auf ein
  Netzlaufwerk wie sshfs. Die Seite warnt davor, verbietet es aber nicht.
- Sicherungen laufen nicht über sshfs, sondern direkt zum Ziel (etwa per SSH).
- Der Pfad aus Sicht des Dienstes ändert sich nie. Compose-Dateien und Libre Workspace merken
  nichts (Bind Mount am alten Pfad).
- Alte Daten werden nie gelöscht, sondern bleiben als Rückfallebene liegen.
- Die Kopie läuft vorab bei laufendem Dienst; gestoppt wird nur für das letzte Delta. Der Dienst
  steht Minuten statt Stunden.

## Wer darf das

Dasselbe Muster wie die [Sicherungen](../v0-4/sicherungen.md), weil root auf dem Server schreibt:

- **Nur Administratoren**, geprüft auf dem Server (`is_staff`), nicht nur in der Oberfläche.
- **Frische Anmeldung** (`require_recent_login`, 15 Minuten) vor jedem Verschieben, Rückgängigmachen
  und Löschen einer alten Kopie. Router mit `session_only=True`, kein Zugang mit API-Schlüssel.
- **Protokoll** jedes Schritts (neue Tabelle nach dem Muster von `BackupAccess`): wer, wann, welcher
  Pfad, von wo nach wo, Ergebnis. Sichtbar nur für Administratoren.
- **Nur erlaubte Wurzeln:** Quellen sind Instanz-Ordner der Apps und Docker-Volumes (Regeln wie
  `app_roots.py`, auch `DENIED_INSTANCE_ROOTS`); zu grobe Pfade (`/`, `/root`, `/etc`, `/usr`,
  `/var`, `/home`, `/srv`, `/data`, `/opt`) sind gesperrt. Ziele nur unterhalb eines eingerichteten
  Speicherorts. Kein `..`, keine Verweise nach außen.
- **Keine Shell:** `rsync`, `mount`, `docker` als Argumentliste mit Frist; Pfade werden vorher
  aufgelöst und gegen die Wurzeln geprüft.
- Jeder Weg prüft gleich: Oberfläche, Endpunkt und Warteschlange.

## Begriffe

| Begriff | Bedeutung |
|---|---|
| **Speicherort** | Name, Basisordner, Mountpunkt, Art (lokal, Netz) und Eignung. Beispiel: „SSD“ `/srv/local`, „Storage Box“ `/data/datamove` |
| **Eignung** | *schnell* (Datenbanken erlaubt) oder *langsam* (nur große, selten geänderte Dateien); Vorgabe aus der Art, änderbar |
| **Umzug** | ein Dienst oder Ordner liegt an einem Speicherort und ist am alten Pfad eingehängt (Bind Mount) |
| **Rückfallebene** | der alte Ordner, umbenannt in `….old-<zeit>`, bleibt bis zum Löschen liegen |
| **Vorab-Kopie** | erste Runde, während der Dienst läuft; verkürzt die Ausfallzeit |
| **Abgleich** | zweite Runde bei gestopptem Dienst, macht die Kopie exakt |

## Die Seite „Speicher“

`AppSidebarLayout`, ein Eintrag in der ersten Gruppe der Seitenleiste neben Apps und Gesundheit.

**Speicherorte** (Karten, `rounded-lg border bg-card`): Name, Belegungsbalken (`ui/progress`,
Farbe über Tokens, Warnung ab 85 %), frei in GB, Statuspunkt mit Tooltip („eingehängt“,
„fehlt“, „langsam – letzte Messung 8 MB/s“). Darunter die Dienste, die dort liegen
(`ui/attachment`, Größe und Statuspunkt). Ein primärer Knopf je Ansicht: **Dienst verschieben**.
Zweitaktionen als Symbolknöpfe `ghost` mit `Hint`: Messung wiederholen, bearbeiten, entfernen.

**Speicherort hinzufügen** (Dialog): erkannte Platten und Mounts aus „Platten und Partitionen“
([0.8](index.md)) zur Auswahl, Basisordner, Name, Art. Beim Speichern ein Test: Schreiben, Lesen,
Löschen und eine Geschwindigkeitsmessung; das Ergebnis steht am Statuspunkt. Der Speicherort
wird erst nutzbar, wenn der Test besteht.

**Leerer Zustand** (`border-dashed bg-card`): „Noch kein Speicherort“ mit einem Knopf; der
Systemspeicher `Ursprung` ist immer da und nicht löschbar.

**Dienste ohne Umzug** liegen am „Ursprung“. Die Liste kommt aus den Apps von Libre Workspace
(Instanz-Wurzel unter `/root/<id>`) und den Docker-Volumes; daher auch Einstieg direkt von der
App-Seite (Docker-Ansicht): Knopf **Verschieben** neben Start und Stopp.

## Dienst verschieben – der Ablauf

Ein Dialog mit fünf Schritten und einer Fortschrittsleiste oben (Schritt 1 von 5). Ein
primärer Knopf je Schritt, „Zurück“ als `ghost`. Tastaturbedienung, Fokus im Dialog.

### 1 Ziel wählen

Liste der Speicherorte als wählbare Zeilen: Name, frei, Statuspunkt. Ungeeignete sind ausgegraut
mit Grund im Tooltip (nicht eingehängt, zu wenig Platz, liegt schon dort). Dazu „Zurück an den
Ursprung“, wenn der Dienst schon umgezogen ist.

Bei einem *langsamen* Ziel und einem Dienst mit Datenbank: gelber Kasten (`bg-muted/40`) mit
„Datenbank auf Netzlaufwerk – kann langsam werden“; Weiter nur nach einem Haken.

### 2 Prüfung (ändert nichts)

Die Erweiterung macht einen Trockenlauf und gibt eine Checkliste zurück, jede Zeile mit Punkt:

| Prüfung | Bei Fehler |
|---|---|
| Pfad ist ein Ordner, nicht zu grob, nicht schon im Ziel | Abbruch |
| Ziel ist eingehängt | Abbruch |
| Platz am Ziel ≥ 110 % des Bedarfs | Abbruch |
| Betroffene Container gefunden (laufende, die den Pfad einbinden – auch oberhalb und unterhalb) | Liste anzeigen |
| Dienste außerhalb von Docker (etwa MariaDB als Systemdienst) | Hinweis: vorher selbst stoppen |
| Ordner enthält die Compose-Datei | Hinweis: danach wird neu gestartet, ohne zweites Projekt |
| Eine Aufgabe läuft für diese App oder ein anderer Umzug läuft | Abbruch (Sperre) |

Unten: „Geschätzte Dauer: Kopie ca. 6 Min, Dienst steht ca. 1 Min“ – aus Größe und gemessener
Geschwindigkeit des Ziels.

### 3 Bestätigen

Zusammenfassung in einem Satz: „**Forgejo** (6,7 GB) von **Ursprung** nach **SSD**. Der Dienst
wird kurz angehalten.“ Eine Option: **Vorab-Kopie** (Vorgabe an; bei kleinen Ordnern aus).
Der primäre Knopf heißt **Jetzt verschieben**; ist die Anmeldung älter als 15 Minuten, öffnet
sich zuerst die Anmeldung.

### 4 Fortschritt

Der Dialog bleibt offen oder wird geschlossen – der Umzug läuft auf dem Server weiter. Ein
Eintrag erscheint bei den Aufgaben in der Glocke (Kopfzeile, `TasksPanel`) und im Task Center, ein Klick öffnet den Dialog wieder.

Stufenliste (wie die Schritte im Installer: wartet, läuft, fertig, fehlgeschlagen,
übersprungen):

1. Platz und Ziel prüfen
2. **Vorab-Kopie** – Balken in Prozent, Geschwindigkeit, Restzeit (aus `rsync --info=progress2`)
3. Dienst anhalten
4. **Abgleich** – Balken, meist Sekunden
5. Umschalten (Bind Mount, `fstab`, Registry)
6. Dienst starten
7. Gesundheit prüfen (Container läuft, Antwort der Adresse, wo bekannt)

Der Kopf des Dialogs sagt ehrlich, wo man steht: bis Stufe 3 **„Dein Dienst läuft weiter“**,
danach **„Dein Dienst steht gerade (seit 40 s)“** mit gelbem Punkt, am Ende **„Läuft wieder“**.
Aktualisierung alle 2 Sekunden (Abfrage wie `AppTaskProgress`; Server-Push gibt es nicht),
`aria-live="polite"` für Stufenwechsel.

**Abbrechen** ist bis Stufe 3 sauber möglich (nichts hat sich geändert, die halbe Kopie wird
verworfen). Ab dem Anhalten gibt es nur **Zurückrollen**, nicht Abbrechen: der Dienst wird
wieder auf dem alten Ort gestartet.

Meldungen zum Ende als Toast unten rechts: „Forgejo liegt jetzt auf SSD“ (`toast.success`) oder
„Verschieben fehlgeschlagen“ mit dem Grund in `description` (`toast.error`); Details im Protokoll
der Aufgabe. Kein Kasten in der Seite.

### 5 Fertig

Ein Satz: wo die Daten liegen, und die Rückfallebene mit Größe: „Alte Daten: 6,7 GB in
`….old-20261031`“. Drei Knöpfe, einer primär:

- **Schließen** (primär)
- **Rückgängig** – derselbe Ablauf in umgekehrter Richtung (`orig`)
- **Alte Kopie löschen** – erst nach 24 Stunden freigeschaltet, mit frischer Anmeldung und
  Bestätigungsdialog; die Seite erinnert nach zwei Tagen mit einem Punkt am Dienst, damit
  Rückfallebenen nicht liegen bleiben und Platz belegen

## Wie es technisch läuft

- **Erweiterung** auf dem Libre-Workspace-Server (`server/websuite/api/`, läuft als root), neue
  Endpunkte unter `data/`:

| Endpunkt | Was |
|---|---|
| `data/tiers/` GET, POST, PATCH, DELETE | Speicherorte, Test und Messung |
| `data/moves/check/` POST | Prüfung (Trockenlauf) mit Checkliste |
| `data/moves/` GET, POST | Liste der Umzüge (Registry), Umzug starten |
| `data/moves/<job>/` GET, DELETE | Stand mit Stufen und Prozent, Abbrechen/Zurückrollen |
| `data/moves/<pfad>/old/` DELETE | alte Kopie löschen |

- **Hintergrundjob** nach dem Muster von `backup.start_restore`/`restore_status`: Statusdatei
  `jobs/<id>.json` (Stufen, Prozent, Geschwindigkeit, Zeitpunkte), Ausgabe in `.log`, Ende in
  `.done`; Prozess mit `start_new_session`, damit er die Anfrage überlebt. Alte Jobs räumt
  `remove_old_jobs` nach 24 Stunden auf.
- **Eine Sperre** (`flock`) lässt nur einen Umzug zugleich laufen und verträgt sich mit der
  Warteschlange (`busy_app_ids`: eine App mit laufender Aufgabe wird nicht verschoben).
- **Wiederaufnahme:** Vorab-Kopie und Abgleich sind mit rsync wiederholbar. Bricht der Server
  mittendrin ab, zeigt die Seite den Job als „unterbrochen“ mit **Fortsetzen** und **Zurückrollen**.
- **Fehlerpfad:** zwischen Anhalten und Starten startet ein Fehler die gestoppten Container
  wieder; der Job endet als fehlgeschlagen mit dem Zustand, den man prüfen soll.
- **Registry und `fstab`:** `/etc/websuite/registry.tsv` mit Pfad, Ziel, Speicherort, Zeitpunkt;
  der Block `# BEGIN websuite` … `# END websuite` in der `fstab` wird bei jeder Änderung komplett
  aus der Registry geschrieben, eigene Zeilen bleiben unberührt, vorher eine Sicherung
  (`fstab.websuite.bak`). Die Option `x-systemd.requires-mounts-for=<Mountpunkt>` hängt den
  Bind Mount hinter den Datenträger. Ein Umzug, den `datamove` angelegt hat, wird erkannt und
  übernommen (Import der alten Registry).
- **Modul-Backend** (`modules/libreworkspace/backend/`): Router `/libreworkspace/speicher`,
  `session_only`, reicht durch wie `backups.py`; die Tabelle für das Protokoll mit Migration.
  Die Speicherorte selbst liegen auf dem Server (Registry), nicht in der WebSuite.
- **Sicherung:** die Registry und die Speicherorte kommen in die Voll-Sicherung (Einstellungen
  von Libre Workspace).

## Randfälle

| Fall | Verhalten |
|---|---|
| Ziel fällt während der Kopie aus | Job schlägt fehl, Dienst läuft weiter (Stufe 2) oder wird auf dem alten Ort gestartet (nach Stufe 3) |
| Platz wird knapp | Abbruch vor Stufe 3, Meldung mit den Zahlen |
| Dienst startet nicht | Stufe 7 rot, Angebot **Rückgängig**; die alten Daten sind unberührt |
| Neustart des Servers | Mounts kommen über `fstab` hinter dem Datenträger; Docker wartet auf den Mount (`RequiresMountsFor`), die Seite zeigt fehlende Mounts als roten Punkt |
| ACL/xattr auf sshfs | Hinweis in der Prüfung: Ziel unterstützt sie nur teilweise |
| Terminal steht im verschobenen Ordner | betrifft nur die Hand-Bedienung; die Seite startet Dienste mit festem Projektnamen |
| Sehr große Ordner (> 100 GB) | Schätzung groß anzeigen, empfehlen: nachts, kein Backup gleichzeitig |

## Texte und Bedienung

- Alle Texte über `t()`, Deutsch und Englisch in `messages`. Kurz, ohne Erklärabsätze;
  Erklärungen in `InfoHint`. Beispiele: „Dienst verschieben“, „Ziel wählen“, „Vorab-Kopie“,
  „Dein Dienst läuft weiter“, „Rückgängig“, „Alte Kopie löschen“.
- Farben nur über Tokens; Status immer Punkt mit Tooltip, nie nur Farbe (zusätzlich Text im
  Stufenkopf).
- Handy (390 px): Dialog als Vollbild, Stufenliste untereinander, Balken über die ganze Breite,
  Knöpfe unten. Bildschirmfotos hell/dunkel bei 390 und 1280 px vor dem Commit.
- Tastatur: Pfeile in der Zielliste, Enter bestätigt, Esc schließt (der Umzug läuft weiter).

## Erweiterung oder Modul?

Zuerst im Modul, nicht als Erweiterung: es ist die Grundfunktion der Plattenverwaltung aus 0.8
und jeder Server braucht sie. Als Erweiterung (`libreworkspace.speicher`) kämen später nur
Zusätze: andere Ziele (SSH-Server, NAS-Freigaben), Haken vor/nach dem Umzug (Datenbank-Dump,
Benachrichtigung), Zeitplan („nachts verschieben“).

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Erweiterung: Speicherorte (Anlegen, Test, Messung), Registry und `fstab`-Block | mittel | ○ |
| Erweiterung: Prüfung (Trockenlauf), Container finden, Platzbedarf | mittel | ○ |
| Erweiterung: Umzug als Hintergrundjob mit Stufen, Prozent, Sperre, Zurückrollen | groß | ○ |
| Erweiterung: Fortsetzen nach Abbruch, Rückgängig, alte Kopie löschen | mittel | ○ |
| Modul: Router, Frischanmeldung, Protokoll-Tabelle, Berechtigungen | klein | ○ |
| Oberfläche: Seite „Speicher“ mit Karten und Belegung | mittel | ○ |
| Oberfläche: Dialog mit fünf Schritten, Fortschritt, Task Center | groß | ○ |
| Einstieg von der App-Seite (Docker-Ansicht) | klein | ○ |
| Import bestehender Umzüge (`datamove`, `movedir`) | klein | ○ |
| Tests: Pfadregeln, Rechte, Abbruch, Zurückrollen, Fehler zwischen Anhalten und Starten | mittel | ○ |
| Browser-Test mit axe, Handy und Desktop | klein | ○ |

**Fertig, wenn** man einen Dienst von der SSD auf die Storage Box und zurück verschieben kann,
ohne ein Terminal, mit Balken und Statusmeldungen, und ein Abbruch oder Fehler den Dienst auf
dem alten Ort wieder laufen lässt.

## Herkunft

- Erfahrungen aus dem Betrieb (Datenbanken nicht auf Netzlaufwerken, Sicherung nicht über sshfs) und
  das Skript `datamove` (Version 1.0), dessen Ablauf hier übernommen ist; das Skript selbst
  gehört nicht ins Repository, die Erweiterung baut die Schritte nach.
- Noch offene Fragen: Soll „Speicher“ auch ganze Docker-Verzeichnisse (`/var/lib/docker`)
  umziehen können? Das braucht ein Zeitfenster und gehört in einen eigenen Schritt.
