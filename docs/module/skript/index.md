# Skript

**Aktuelle Version:** v0.13.0 (Beta)

braucht Core `>=1.0,<2.0` (die Funktionen fürs Team ab 1.3.8) · Code in
[`modules/scripts/`](../../../modules/scripts/module.json)

Verkaufsskripte auswendig lernen — Abschnitt für Abschnitt, mit Wiederholung nach Plan. Die
Skripte entstehen in Word und kommen nach jeder Runde Anrufe neu herein; geübt wird getippt,
gesprochen und als Kette, bis ein Skript 100 Mal ganz durchgegangen ist. Seit 0.12 auch im
Team: ein Skript für eine Gruppe freigeben, jede lernt es selbst, die Leitung sieht den Stand.

| Seite | Inhalt |
|---|---|
| [So geht’s](hilfe.md) | Anleitung für Nutzer: erstes Skript, Lernplan, im Team, Fragen — über „?“ in der App |
| [Lernlogik](lernlogik.md) | Ein Übungsdurchgang: Staffel, Hinweisstufen, Kette, Mitschnitt, Durchgänge |
| [Gespräch üben](gespraech.md) | Das System spielt den Kunden und gibt vor, welche Variante des Gesprächs drankommt |
| [Word-Import und Export](word.md) | Skripte aus Word, Fassungen, und zurück |
| [Word-Spezifikation](word-import-export.md) | Die Spezifikation, nach der der Import gebaut wurde |
| [Roadmap](roadmap/index.md) | Was in welcher Version des Moduls kommt |

## Seiten

| Adresse | Seite |
|---|---|
| `/scripts` | Alle Skripte |
| `/scripts/import` | Skript aus Word einlesen |
| `/scripts/practice` | Fällige Übung — die Termine entscheiden, was drankommt |
| `/scripts/einstellungen` | Einstellungen der App: Bewertung, Spracherkennung, Erinnerung, Aufnahmen, Erweiterungen |
| `/scripts/team` | Lernstand des Teams (Recht `scripts.team`) |
| `/scripts/<id>` | Das Skript: Abschnitte, Fassungen, Durchgänge „x von 100" |
| `/scripts/<id>/edit` | Bearbeiten |
| `/scripts/<id>/video` | Teleprompter und Aufnahme (Erweiterung `scripts.video`) |
| `/scripts/<id>/practice` | Tippübung |
| `/scripts/<id>/audio-practice` | Sprechübung, mit Mitschnitt |
| `/scripts/<id>/master-practice` | Kette: A, dann A+B, dann A+B+C |
| `/scripts/<id>/conversation` | Gespräch: das System spielt den Kunden, Variante für Variante |

Angemeldet wird das Modul in [`module.ts`](../../../modules/scripts/frontend/module.ts)
(App-Menü, Einstellungen unter `/scripts/einstellungen`, Tabellennamen der Sicherung) und in
[`apps.py`](../../../modules/scripts/backend/apps.py) (Tabellen, Endpunkte, Sicherungsbeitrag).

## Tabellen

Alle erben `Owned` aus dem Core (siehe [Datenmodell](../../backend/datenmodell.md)) und
stehen in [`tables.py`](../../../modules/scripts/backend/tables.py).

| Tabelle | Was |
|---|---|
| `scripts` | Das Skript, mit `current_version`, der Sorte `kind` (`phone` oder `video`), `archived`, `is_template`; teilbar (`share_level`, `owner_name`) |
| `script_learning` | Stand eines Kontos am ganzen Skript: Kette, gemeistert, Meisterprüfung (seit 0.12, je Konto) |
| `script_sections`, `script_branches`, `script_open_answers` | Der Baum: Passagen, Antworten der Gegenseite, offene Antworten |
| `script_versions` | Jede Word-Runde als Fassung, samt Schnappschuss und Originaldatei |
| `learning_progress` | Stand je Abschnitt und Konto: Zuverlässigkeit, Hinweisstufe, Abstand und nächster Termin |
| `practice_attempts` | Jeder Übungsversuch, mit `script_version` |
| `delivery_runs` | Vortragsläufe der Sprechübung, mit `script_version` |
| `script_runs` | Jeder vollständige Durchgang — der Zähler „x von 100", beim Gespräch mit der Variante |
| `audio_recordings`, `video_recordings` | Mitschnitte, ein Modell `Recording` mit zwei Tabellennamen |

### Teilen im Team

Seit [0.12](roadmap/v0-12/index.md) gibt der Besitzer ein Skript für Gruppen frei, zum Lesen oder
Bearbeiten — mit dem Baustein des Core ([Teilen mit Gruppen](../../roadmap/v1-3-8/index.md#teilen-mit-gruppen)).
`scripts` ist `sharable`, `script_sections`, `script_branches` und `script_versions` folgen dem
Skript (`shared_with="script"`). Alles, was ein Konto beim Üben erzeugt — `learning_progress`,
`practice_attempts`, `script_runs`, `delivery_runs`, `script_learning`, die Aufnahmen und offene
Antworten — bleibt je Konto und darf auf geteilte Abschnitte zeigen. Was ein Mitglied mit
„Bearbeiten“ anlegt, gehört dem Besitzer; löschen und teilen nur er.

### Endpunkte

| Pfad | Was |
|---|---|
| `GET /api/scripts/overview` | Lernstand je sichtbarem Skript für die Liste (eine Anfrage) |
| `GET /api/scripts/team` | Lernstand des Teams — nur mit dem Recht `scripts.team` |
| `GET /api/scripts/storage` | Platz der eigenen Aufnahmen je Skript |
| `POST /api/scripts/storage/cleanup` | Eigene Aufnahmen älter als `days` Tage löschen |
| `GET /api/scripts-coach/status`, `POST /api/scripts-coach/feedback` | KI-Coach (Erweiterung `scripts.coach`, nur Sitzung, Recht `ki.chat`) |

`overview` nennt bei eigenen Skripten unter `shared` die Gruppen der Freigabe — dafür steht auf der
Karte „Geteilt mit …“.

Zeitpläne: `scripts.reminder` (stündlich, Meldung einmal am Tag je Konto) und `scripts.cleanup`
(täglich, Frist `recordings_keep_days` je Konto). Die Suche in der Kopfzeile bekommt Skripte über
`register_search` ([`search.py`](../../../modules/scripts/backend/search.py)).

## Erweiterungen

| Erweiterung | Was | Platz im Modul |
|---|---|---|
| `scripts.whisper` | Erkennung auf dem Gerät mit Whisper (`@huggingface/transformers`) | `registerLocalRecognition` (`frontend/lib/localRecognition.svelte.ts`) |
| `scripts.word` | Word lesen (Import, neue Fassung) und schreiben (Export) — `jszip`, `@xmldom/xmldom` | `registerScriptReader`, `registerScriptExporter` (`frontend/lib/documentFormats.ts`) |
| `scripts.video` | Teleprompter (Tempo in Wörtern pro Minute, Schrift, Spiegeln, Tastatur) und Aufnahme mit der Kamera nach Zustimmung; Hochladen in die eigenen Aufnahmen | `registerScriptMode` (`frontend/lib/scriptModes.ts`), `saveRecording`, `useVideoRecorder`, `RecordingsList` (`public/components.ts`) |
| `scripts.coach` | Rückmeldung der KI nach einem gesprochenen Durchgang, nur aus dem Wortvergleich; braucht das Modul [KI](../ki/index.md) | Platz `scripts.run.feedback` in der Sprechübung, `visible_sections()` (`public/visible.py`) |

Whisper, Word und Video nur im Frontend, der Coach mit eigenem Endpunkt; geschaltet unter
Einstellungen → Skript üben. Ohne sie nimmt das Modul die Erkennung des Browsers, liest Text (.md,
.txt) und hat keinen Teleprompter und keinen Coach.

### Durchgänge

`ScriptRun` hält jeden vollständigen Durchgang durch ein Skript — `channel` (`typed`,
`spoken`, `chain`, `talk`), `script_version` wie an den Übungsversuchen, `completed_at`,
und bei `talk` in `variant` den gegangenen Weg (Migration `0013`). Der Zähler
„x von 100" auf der Skriptseite ist die Anzahl dieser Zeilen. Sie gehen mit dem Skript
(Kaskade) und stehen in der Sicherung unter `script_runs`. Wann gezählt wird, steht unter
[Lernlogik](lernlogik.md#durchgänge-das-ziel-von-100).

### Sorte: Telefon oder Video

`Script.kind` ist `phone` (Vorgabe, auch für alle Skripte von vorher) oder `video`. Ein Feld
und kein Tag, weil es Verhalten steuert: ein Videoskript hat keine Kette in der Modusleiste,
und die Anrufansicht des CRM bietet nur Telefonskripte an. Gewählt wird im Editor.

### Bedeutung beim Anruf

Seit [0.11](roadmap/v0-11/index.md) kann eine Antwort (`script_branches.outcome`) und ein
Abschnitt (`script_sections.outcome`) sagen, was er für einen Anruf bedeutet. Gespeichert
wird ein freier Schlüssel, leer heißt nichts. Der Editor bietet bei Telefonskripten an:

| Schlüssel | Deutsch | Englisch |
|---|---|---|
| `appointment` | Termin vereinbart | Appointment booked |
| `callback` | Rückruf | Call back |
| `interested` | Interessiert | Interested |
| `not_interested` | Kein Interesse | Not interested |
| `wrong_contact` | Falscher Ansprechpartner | Wrong contact |
| `won` | Gewonnen | Won |

Das Modul kennt das CRM nicht. Was ein Schlüssel auslöst — Status, Termin —, entscheidet das
[CRM](../crm/index.md); es liest die Bedeutungen über `pathOutcomes()` aus `public/`.
Schlüssel werden nie umbenannt, nur hinzugefügt: alte Gespräche und Skripte tragen sie weiter.

## Öffentliche Schnittstelle

Was andere Module benutzen dürfen, steht in [`public/`](../../../modules/scripts/public/README.md):
der Skriptbaum und zwei Ladefunktionen für die Anrufansicht des [CRM](../crm/index.md), die
Bedeutungen beim Anruf (`OUTCOMES`, `outcomeLabelKey()`, `pathOutcomes()`), und ein
Demo-Telefonskript für dessen Demo-Daten.

## Dateien

Aufnahmen und Word-Vorlagen gehen über
[`media.py`](../../../modules/scripts/backend/media.py): Datei und Metadaten in **einem**
Request und einer Transaktion, ausgeliefert nur nach Prüfung des Eigentümers. Wird eine
Zeile gelöscht — auch über eine Kaskade —, löscht
[`signals.py`](../../../modules/scripts/backend/signals.py) ihre Datei mit;
`manage.py cleanup_media` räumt den Bestand auf.
