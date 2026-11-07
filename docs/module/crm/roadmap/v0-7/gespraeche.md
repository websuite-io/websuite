# Gespräche — Notizen, Vorlagen, Transkripte und Aufnahmen

**Status:** ✅ gebaut am 28.10.2026 als Erweiterung **`crm.gespraeche`** 0.1.0 (Beta). Braucht
Core 1.3. Gehört zu [CRM 0.7](index.md#gespräche).

Gewünscht am 28.10.2026: „Ich will im CRM auch eine Funktion haben für Opening, Setting, Closing
und Kunden-Meetings, mir Notizen zu machen und diese zu speichern. Wenn es Transkripte oder
Videoaufzeichnungen gibt, soll man die da auch speichern können.“ Dazu: „Es soll auch möglich sein,
Vorlagen zu erstellen.“

**Warum 0.7 und nicht 1.0:** 0.7 sammelt die Erweiterungen, mit denen das CRM im Vertrieb mehr kann
(Anrufe, Nextcloud-Ordner, Terminbuchung, Telefonie); Gespräche gehören in dieselbe Reihe und
nutzen den Nextcloud-Ordner aus 0.7. 1.0 ist für saubere Daten (Dubletten, Import, Wiedervorlagen)
reserviert und braucht Core 1.3.8 — Gespräche brauchen nichts davon.

**Warum eine Erweiterung:** nicht jeder Kunde führt Gespräche mit Transkripten und Aufnahmen
([Grundsatz](../../../../konzept/erweiterungen.md)). Abgeschaltet sind Seiten, Abschnitt,
Einstellungen, Router, Tabellen in `/api/db`, Sicherung, MCP-Werkzeuge und das Signal weg; die Daten
bleiben.

## Was gebaut ist

| Punkt | Status |
|---|---|
| **Gespräch** (Tabelle `crm_gespraeche`, je Unternehmen wie die Chronik): Art, Datum und Uhrzeit, Dauer, Ort, Link (nur `http(s)`, im Browser `safeHref`), Kontakte der Organisation, Teilnehmer aus dem Team, Notizen, Ergebnis, nächster Schritt, Ersteller | ✅ |
| **Arten** in den Einstellungen: Opening, Setting, Closing, Kundenmeeting voreingestellt; Name, Farbe (Tokens `chart-1…5`), Reihenfolge, an/aus, neue Arten; gespeicherte Gespräche behalten ihre Art | ✅ |
| **Status als Vorschlag:** je Art ein Status (Closing → „Kunde“); gesetzt nur mit Haken beim Speichern (`set_status`), über `crm/public.set_organization_status` samt Chronik | ✅ |
| **Chronik:** je Gespräch eine Notiz „Gespräch: Closing“ mit Ergebnis und nächstem Schritt; nachgeführt beim Ändern, gelöscht mit dem Gespräch | ✅ |
| **Vorlagen** (`crm_gespraeche_templates`): je Art eine oder mehrere, eine Voreinstellung (Stern), Reihenfolge, für alle Unternehmen oder für eines (`companies.settings_company`); vier Beispiele mitgeliefert. Platzhalter `{organisation}`, `{ansprechpartner}`, `{kontakte}`, `{datum}`, `{uhrzeit}`, `{art}`, `{ich}`, `{teilnehmer}` — ersetzt per regulärem Ausdruck wie bei den Automationen, nie `format`/`eval`. Beim Anlegen steht die Vorlage der Art in den Notizen; „Ohne Vorlage“ geht, Selbstgeschriebenes ersetzt sie nur nach Rückfrage | ✅ |
| **Dateien** (`crm_gespraeche_files`): Transkripte `.txt .vtt .srt .md .docx .pdf`, Videos `.mp4 .webm`, Audio `.m4a .mp3`; Typ am Inhalt (erste Bytes) — passt er nicht zur Endung, wird abgelehnt; Namen ohne Pfad und Sonderzeichen; höchstens 20 je Gespräch | ✅ |
| **Text auslesen:** vtt/srt ohne Kopf, Nummern, Zeiten und Formatierung (Sprecher bleiben), docx die Absätze (mit `zipfile`, ohne XML-Parser, entpackt höchstens 50 MB), txt/md wie sie sind; durchsuchbar in Liste, Einzelansicht und MCP. PDF nur als Datei — es gibt im Projekt keine Bibliothek dafür | ✅ |
| **Ablage:** mit Nextcloud-Ordner am Kunden (`crm.nextcloud`, gelesen über `crm/public.organization_folder`) in `<Kundenordner>/Gespräche/<Datum> <Art>/` per WebDAV (`MKCOL`, `PUT` mit `If-None-Match: *`, Zähler statt Überschreiben, gestreamt); sonst lokal im Medienspeicher. Einstellbar „Nextcloud, sonst Server“ oder „immer Server“. Scheitert Nextcloud, wird nichts still lokal abgelegt | ✅ |
| **Grenze:** je Datei einstellbar (Voreinstellung 500 MB, höchstens 2048 MB); zu große Anfragen scheitern an ihrer Länge, bevor Django sie liest; im Browser schon beim Wählen. Fortschritt beim Hochladen | ✅ |
| **Ausliefern** nie als Seite: `nosniff`, `Content-Disposition`, `Content-Security-Policy: sandbox`; lokal über `X-Accel-Redirect` (Caddy liefert Byte-Ranges), in der Entwicklung Byte-Ranges in Django; aus Nextcloud durchgereicht mit `Range` | ✅ |
| **Oberfläche:** Abschnitt „Gespräche“ an der Organisation (Platz `crm.organization`), Sheet „Gespräch anlegen“, Einzelansicht `/crm/gespraeche/<id>` mit Notizen, Video-/Audio-Spieler, Transkript mit Suche und markierten Treffern (ohne `{@html}`), Dateien mit `ui/attachment`; Seite „Gespräche“ in der Seitenleiste des CRM mit Filter nach Art, Zeitraum, Teammitglied und Suche in Notizen und Transkripten | ✅ |
| **Einstellungen** unter CRM → Einstellungen → Gespräche (nur Admins, Router nur mit Sitzung): Arten, Ablage, Grenze, Vorlagen | ✅ |
| **MCP:** `gespraeche_list`, `gespraeche_get` (mit Text der Transkripte), `gespraeche_create` (ändernd) — dieselben Prüfungen wie die API | ✅ |
| **Sicherung:** Gespräche, Vorlagen und Dateien; lokale Dateien mit Inhalt (Typ wieder am Inhalt), Dateien in Nextcloud als Verweis | ✅ |
| **Tests:** 36 in `test_gespraeche.py` (Rechte, Unternehmen, Upload, Ausliefern, Text, Nextcloud gemockt, Vorlagen, Einstellungen, Demo, MCP, Sicherung, aus heißt aus), 6 in `logic.test.ts` | ✅ |
| **KI: „Zusammenfassen“ am Transkript** — Ergebnis erst nach Bestätigung in die Notizen | ○ offen, siehe unten |

Erledigt: 28.10.2026 (`crm.gespraeche` 0.1.0, Beta).

## Entscheidungen

| Frage | Entscheidung |
|---|---|
| Wer sieht und ändert? | Wer die Organisation sieht **und** das Unternehmen des Gesprächs (wie die Chronik); ändern jeder davon, löschen nur der Ersteller oder ein Admin. Vorlagen verwalten nur Admins. |
| Kontakte und Teilnehmer | als Liste von Kennungen (JSON) am Gespräch, nicht als Verknüpfungstabelle — eine Tabelle in Sicherung und `/api/db`; wer fehlt, fällt beim Lesen weg |
| Datei in Nextcloud löschen? | Nein — gelöscht wird der Verweis; die Datei bleibt im Kundenordner (der gehört dem Kunden). Lokale Dateien gehen mit der Zeile. |
| Upload-Grenzen in Django und Caddy | `DATA_UPLOAD_MAX_MEMORY_SIZE` gilt nicht für Dateien, Django schreibt Dateien über 2,5 MB in den Zwischenspeicher; gunicorn (`gthread`) bricht lange Anfragen nicht ab. Die Grenze prüft der Endpunkt an `Content-Length` (Baustein des Core, `uploads.py`) — aus den Dateien, die noch ans Gespräch passen, höchstens fünf je Anfrage (die Oberfläche schickt mehr nacheinander). Caddy begrenzt den Rumpf seit 28.10.2026 (2100 MiB). |
| Einstellungen und Demo | Der Router der Einstellungen ist `session_only`: kein Schlüssel und auf einer Demo kein Demo-Konto stellt die Grenze hoch. Gespräche und Vorlagen sind Daten — Demo-Konten dürfen sie. Dabei fiel auf, dass die Demo-Tür einen `session_only`-Router unter dem eines Moduls offen ließ — behoben (Commit „Sicherheit: Demo-Tür zählt den Router, dem die Adresse gehört“). |

## Sicherheits-Review vom 28.10.2026

✅ Behoben, je mit Test: Word-Dateien werden in einem linearen Durchlauf gelesen, entpackt höchstens
10 MB `document.xml`; Uploads höchstens fünf Dateien je Anfrage, die Grenze der Anfrage aus den
Dateien, die noch passen. **Erledigt:** 28.10.2026.

## Offen

- **KI „Zusammenfassen“:** Die Erweiterung läuft ohne das Modul KI; `depends_on: ["ki"]` würde sie
  ohne KI ganz abschalten, und `crm.ki` darf nicht aus `crm.gespraeche` lesen. Weg: `crm.gespraeche`
  meldet in `crm/public` einen Anbieter „Text eines Gesprächs“ an, `crm.ki` meldet bei der KI einen
  Kontext `crm.gespraech` an und füllt einen Platz `crm.gespraeche.assist` am Transkript mit dem
  `SuggestButton` (Feld `notes`) — Übernahme erst nach Bestätigung. ½ Tag.
- **Text aus PDF:** braucht eine Bibliothek (etwa `pypdf`) in `core/backend/requirements.txt`.
- **Aufnahme im Browser** (Mikrofon) und Transkribieren (Whisper) — mit `scripts.whisper` aus
  [Skript 0.10](../../../skript/roadmap/v0-10/index.md#funktionen-als-erweiterungen).
- Großer Upload nach Nextcloud: der Browser zeigt den Fortschritt bis zum Server, danach „Wird
  abgelegt …“ ohne Prozent; der Zwischenspeicher liegt in `/tmp` — Punkt in
  [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#große-dateien-hochladen).
- Lokale Dateien, deren Zeile gelöscht wird, während die Erweiterung aus ist (etwa mit ihrer
  Organisation), bleiben auf der Platte liegen (das Signal ruht — aus heißt aus).
