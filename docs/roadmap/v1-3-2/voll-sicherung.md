# Voll-Sicherung: der ganze Server in einer Datei

**Stand:** Plan vom 22. Oktober 2026. Gehört zu [Core 1.3.2](index.md); der Teil von Libre Workspace
steht in [Libre Workspace 0.8](../../module/libreworkspace/roadmap/v0-8/index.md#voll-sicherung).

**Gewünscht (22.10.2026):** Nicht nur ein Konto (heute: Einstellungen → Daten,
[Kontosicherung](../../backend/einstellungen-und-sicherung.md)), sondern **alles** — WebSuite und
Libre Workspace — als **eine Datei** herunterladen. Bei einer Neuinstallation steht unten auf der
Startseite klein „Sicherung einspielen“; ein Klick öffnet das Einspielen, und man wählt „nur
WebSuite“ oder „auch Libre Workspace“.

**Entschieden (22.10.2026):**

- **Daten von Libre Workspace wählbar:** beim Erstellen „WebSuite und Einstellungen von Libre
  Workspace“ (klein) oder „auch alle Dateien“ (Nextcloud, Mail … — groß). Beim Einspielen dieselbe
  Wahl, soweit die Datei es enthält.
- **Mit Passwort verschlüsselt:** die Datei enthält alle Geheimnisse und Kundendaten. Ohne Passwort
  ist sie nutzlos.
- **Einspielen mit Code aus der Installation:** `install.sh` zeigt im Terminal einen einmaligen
  Code. Nur mit ihm nimmt ein frischer Server eine Sicherung an — niemand Fremdes kann etwas
  hochladen, bevor es ein Konto gibt.

## Was hinein kommt

| Teil | Woher | Immer? |
|---|---|---|
| Datenbank der WebSuite | `pg_dump -Fc` als Dienst-Benutzer (Eigentümer der Datenbank) | ja |
| Datenordner | `DATA_DIR`: Medien, Lizenz, Module (`modules.json`, Freigaben), Marke, Pakete aus dem Store (`packages/`) — ohne `static`, `jobs`, `trash`, Zwischenspeicher | ja |
| Einstellungen des Servers | `/etc/modulstack/modulstack.env`: Schlüssel, Datenbank, OIDC, SMTP | ja |
| Versionen | Core, Kanal, Module mit Version — beim Einspielen geprüft | ja |
| Systemangaben | Name des Servers, Prozessor (Kerne), Arbeitsspeicher, Platten (Größe, belegt), eingebundene Laufwerke (Storage Box, Netzlaufwerke), Betriebssystem, Version von Libre Workspace | ja |
| Libre Workspace: Einstellungen | Konfiguration, Apps und ihre Einstellungen, Benutzer und Gruppen (über die Erweiterung, root) | wählbar |
| Libre Workspace: Daten | Nextcloud-Dateien, Mail, Apps-Daten — aus der letzten Borg-Sicherung (`borg export-tar`) oder direkt | wählbar |

## Format

Eine Datei `websuite-<server>-<datum>.wsbak` (der Name des Servers steht schon im Dateinamen): ein
**tar-Strom**, verschlüsselt mit dem Passwort.

- Schlüssel aus dem Passwort mit **scrypt** (Salz in der Kopfzeile), verschlüsselt in Stücken mit
  **AES-256-GCM** — jedes Stück hat seine Prüfsumme, das letzte ist als letztes markiert: eine
  abgeschnittene oder veränderte Datei wird erkannt, bevor etwas eingespielt wird.
- Darin `manifest.json` (Versionen, Teile, Größen, Prüfsummen), dann die Teile.
- Groß wird es nur mit den Daten von Libre Workspace; der Strom wird nie ganz in den Speicher gelesen.

## Erstellen

Unter Einstellungen → Daten → **Voll-Sicherung** (nur Administratoren, frisch angemeldet, nicht mit
API-Schlüssel): Umfang wählen, Passwort vergeben (zweimal), „Erstellen“. Ein Auftrag im Hintergrund
mit Fortschritt legt die Datei in den Datenordner; danach „Herunterladen“ (als Anhang, fortsetzbar)
und „Löschen“. Die letzte Sicherung bleibt, bis man eine neue macht.

## Einspielen

1. **Neuer Server:** `install.sh` (oder `get.sh`) zeigt am Ende einen **Code für die
   Wiederherstellung** — zufällig, gilt 24 Stunden und nur, solange es noch kein Administratorkonto
   gibt. Gespeichert wird nur sein Hash.
2. Auf der Anmeldeseite unten klein **„Sicherung einspielen“** → Seite `/wiederherstellen`: Code,
   Datei (in Stücken hochgeladen, fortsetzbar), Passwort.
3. Die WebSuite prüft Passwort, Unversehrtheit und Versionen (der Core darf gleich oder neuer sein)
   und zeigt den Inhalt — dazu ein **Vergleich „alter Server ↔ dieser Server“** aus den
   Systemangaben (Prozessor, Arbeitsspeicher, Platten, eingebundene Laufwerke wie die Storage Box):
   was hier **weniger** ist oder **fehlt**, steht rot da. Gibt es Rotes, muss man vor dem Einspielen
   eine Warnung bestätigen (gewünscht am 22.10.2026). Wahl: **nur WebSuite** oder **auch Libre Workspace** (Einstellungen, ggf.
   Daten — nur, wenn Libre Workspace auf diesem Server läuft).
4. Ein Auftrag spielt ein: Datenbank (`pg_restore --clean`), Datenordner, Pakete aus dem Store
   (wie nach einem Core-Update), Einstellungen des Servers — die schreibt **root** über einen
   Auftrag wie beim Update (`DATA_DIR/restore-request`, nur bekannte Schlüssel), nie die App.
   Libre Workspace über die Erweiterung (root). Danach Neustart und Anmeldung mit den Konten aus der
   Sicherung.
5. In einer bestehenden Installation geht dasselbe unter Einstellungen → Daten — dort braucht es
   statt des Codes eine frische Anmeldung als Administrator; vorher wird der jetzige Stand gesichert.

## Sicherheit

- Erstellen und Herunterladen: Administrator, frisch angemeldet, Pfade in `SESSION_ONLY`.
- `/api/restore/…` ist **ohne Anmeldung** erreichbar (Eintrag in `ANONYMOUS`), aber nur mit gültigem
  Code, nur solange es keinen Administrator gibt, mit Bremse gegen Raten; der Code wird nach dem
  Einspielen ungültig.
- Die Datei wird nie als Seite ausgeliefert (`Content-Disposition: attachment`,
  `application/octet-stream`); im Datenordner liegt sie nur für den Dienst lesbar.
- Archivprüfung beim Entpacken wie im Installer (Pfade, Verweise, Größe).

## Stufen

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | Format: Verschlüsselung (scrypt, AES-256-GCM in Stücken), tar-Strom, `manifest.json` mit Systemangaben — mit Tests gegen Abschneiden und Verändern | 1 Tag | ✅ |
| 2 | Erstellen: Auftrag „WebSuite“ (Datenbank, Datenordner, Einstellungen), Einstellungen → Daten mit Fortschritt, Herunterladen | 1½ Tage | ○ |
| 3 | Einspielen in eine bestehende Installation (Administrator), root schreibt die Einstellungen | 1½ Tage | ○ |
| 4 | Frischer Server: Code aus `install.sh`, Link auf der Anmeldeseite, Seite `/wiederherstellen`, Hochladen in Stücken, Vergleich alter ↔ neuer Server mit Warnung | 2 Tage | ○ |
| 5 | Libre Workspace: Einstellungen und (wählbar) Daten — [Libre Workspace 0.8](../../module/libreworkspace/roadmap/v0-8/index.md#voll-sicherung) | 2–3 Tage | ○ |

**Erledigt (Stufe 1, 22.10.2026):** `core/backend/platform/fullbackup/` — `crypto.py` (Kopf mit
Salz und scrypt-Stärke, Stücke von 1 MiB mit AES-256-GCM; Zähler und „letztes Stück“ gehen in die
Prüfsumme ein), `archive.py` (tar-Strom, `manifest.json` zuerst, `read_manifest` und `verify` lesen nur
nach vorn, Verweise kommen nicht mit, Dateiname `websuite-<server>-<datum>.wsbak`), `system.py`
(Prozessor, Arbeitsspeicher, Platten, eingebundene Netzlaufwerke, Betriebssystem; `compare` markiert,
was auf dem neuen Server weniger ist oder fehlt). Tests: falsches Passwort, abgeschnitten, letztes
Stück fehlt, verändert, umsortiert, angehängt, fremde Datei, Vergleich.

**Fertig, wenn** ein Server als Datei gesichert und auf einem frisch installierten Server mit Code
und Passwort eingespielt werden kann — mit allen Konten, Daten, Modulen und Einstellungen, und auf
Wunsch mit Libre Workspace.
