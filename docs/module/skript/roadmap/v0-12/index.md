# Skript 0.12 — fürs Team (Zwischenstand zu 1.0)

**Status:** ✅ fertig (28. Oktober 2026), Beta. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md)
(Teilen mit Gruppen, Meldungen, Suche über alle Module, Hilfe-Verweis, Prüfung der Sprachen).

0.12 ist der erste Teil des Plans für [1.0](../v1-0/index.md). Eine Zwischenversion statt 1.0,
weil noch Punkte des Plans und der [Kriterien für 1.0](../../../weg-zu-1-0.md#kriterien-für-10)
offen sind (Video und Coach als Erweiterungen, Prüfung am echten Handy, Demo-Daten) — was genau,
steht in der [Tabelle von 1.0](../v1-0/index.md). Deshalb `"stage": "beta"` in `module.json`.

## Neu in dieser Version

- **Neu:** **Skripte im Team teilen:** Ein Skript lässt sich für eine Gruppe freigeben, zum Lesen oder zum Bearbeiten. Jede und jeder lernt es trotzdem selbst – der Lernstand bleibt bei dir, eine neue Fassung erreicht alle.
- **Neu:** **Lernstand des Teams:** Wer das Recht „Lernstand des Teams sehen“ hat, sieht je geteiltem Skript, wie weit jedes Mitglied ist und wer fällig ist – ohne Aufnahmen oder getippte Texte.
- **Neu:** **Vorlagen:** Ein neues Skript entsteht aus einer Vorlage – Kaltakquise, Rückruf oder Einwände – oder aus einer eigenen Vorlage, die du aus einem Skript speicherst.
- **Neu:** **Suche, Ordner und Archiv:** Die Liste sucht in Titeln und im Text der Abschnitte, filtert nach Tags und zeigt Geteilte, Archiv und Vorlagen getrennt. Archivieren statt Löschen – mit einem Klick zurück.
- **Neu:** **Erinnerung:** Einmal am Tag erinnert die Glocke oben an fällige Übungen; abschaltbar in den Einstellungen.
- **Neu:** **Aufnahmen aufräumen:** Die Einstellungen zeigen den Platz deiner Aufnahmen je Skript und löschen auf Wunsch alles, was älter ist als eine Frist.
- **Neu:** **Skripte in der Suche oben:** Die Suche im App-Menü (⌘K) findet Skripte nach Titel und Text.
- **Neu:** **Hilfe auf jeder Seite:** Das „?“ oben öffnet die Anleitung zur Seite, auf der du bist.
- **Geändert:** **Whisper und Word sind Erweiterungen:** Die Erkennung auf dem Gerät und Word-Dateien lassen sich unter Einstellungen → Skript üben ein- und ausschalten; ohne sie ist das Modul schlanker.
- **Geändert:** **Englisch vollständig:** Die letzten festen deutschen Texte der Oberfläche sind übersetzt, auch die Zähler nach dem Einspielen einer Sicherung.
- **Geändert:** **Schnellere Liste:** Die Liste der Skripte lädt mit wenigen Anfragen, auch bei Hunderten von Skripten.
- **Behoben:** **Wortvergleich nicht nur in Farbe:** Falsche, fehlende und zusätzliche Wörter tragen eigene Formen und werden vorgelesen.

### Backend

- **Neu:** **Teilen:** `scripts` ist teilbar (`Table(sharable=True)`), Abschnitte, Zweige und Fassungen folgen (`shared_with="script"`); Lernstand, Versuche, Durchgänge und Aufnahmen bleiben je Konto.
- **Neu:** **Stand je Konto am Skript:** `script_learning` (Kette, gemeistert, Meisterprüfung) statt der Spalten am Skript; Migration `0016` übernimmt den bisherigen Stand für den Besitzer.
- **Neu:** **Endpunkte:** `/api/scripts/overview`, `/api/scripts/team` (Recht `scripts.team`), `/api/scripts/storage`, `/api/scripts/storage/cleanup`.
- **Neu:** **Zeitpläne:** `scripts.reminder` (stündlich, einmal am Tag je Konto) und `scripts.cleanup` (täglich, Frist je Konto).
- **Geändert:** **`LearningProgress.section`** ist ein Fremdschlüssel statt 1:1 (Migration `0015`), dazu `Script.archived` und `Script.is_template`.

## Was 0.12 aus dem Plan für 1.0 enthält

| Punkt | Status |
|---|---|
| Skripte im Team teilen | ✅ |
| Lernstand des Teams | ✅ |
| Vorlagen | ✅ |
| Suche und Ordner, Archiv | ✅ |
| Erinnerung an fällige Übungen | ✅ |
| Speicher aufräumen | ✅ |
| `scripts.whisper`, `scripts.word` | ✅ |
| Englisch vollständig | ✅ |
| Tests der Wege, Sicherheit, Barrierefreiheit (Grundlagen), Sicherung, Nutzer-Doku | ✅ |

## Sicherheits-Review vom 28.10.2026

✅ Behoben, je mit Test: der Lernstand des Teams zeigt Leitenden nur Mitglieder ihrer eigenen Gruppen
und Unternehmen (Administratoren alle Gruppen); die MCP-Werkzeuge lesen geteilte Skripte über dieselbe
Freigabe wie die App und schreiben nur eigene. **Erledigt:** 28.10.2026.

Einzelheiten und das, was bis 1.0 fehlt: [Skript 1.0](../v1-0/index.md).
