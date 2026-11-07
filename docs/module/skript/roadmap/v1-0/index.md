# Skript 1.0 — fürs Team, mit Historie

**Status:** 🚧 in Arbeit — der erste Teil ist als [0.12](../v0-12/index.md) fertig (28.10.2026), der zweite als [0.13](../v0-13/index.md) (29.10.2026); offen ist nur noch die Prüfung am echten Handy (PostgreSQL ✅ 29.10.2026). Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Prüfung der Sprachen, Barrierefreiheit). Davor
kommen [0.9](../v0-9/index.md) (Video, Teleprompter) und [0.10](../v0-10/index.md) (Historie); was
dort steht, wird hier nicht wiederholt.

**Heute (0.11):** Skripte aus Word, Fassungen mit Unterschied, Baum mit Verzweigungen, Lernen
nach Plan (Tippen, Sprechen, Kette), Gespräch üben, Bedeutung an Antworten für das CRM, Widget,
Sicherung, MCP; 100 Tests im Backend, 22 im Frontend. Das reifste Modul — es fehlt vor allem
der Schritt vom Einzelnen zum Team: Jedes Skript gehört einem Konto (`Owned`), ein Vertrieb mit
fünf Leuten pflegt heute fünf Kopien.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Skripte im Team teilen:** ein Skript für eine Gruppe freigeben (lesen oder bearbeiten), Lernstand bleibt je Konto; neue Fassung erreicht alle | 2–3 Tage | ✅ |
| **Lernstand des Teams** für Leitende (Recht `scripts.team`): wer hat welches Skript wie sicher, wer ist fällig — ohne Mitschnitte zu öffnen | 1½ Tage | ✅ |
| **Vorlagen:** neues Skript aus einer Vorlage (Kaltakquise, Rückruf, Einwände), mitgeliefert, eigene Vorlagen aus einem Skript | 1 Tag | ✅ |
| **Suche und Ordner** in der Liste: Volltext über Abschnitte, Tags als Filter, Archivieren statt Löschen | 1 Tag | ✅ |
| **Erinnerung an fällige Übungen** über die Meldungen des Core (einmal am Tag, abschaltbar je Konto) | ½ Tag | ✅ |
| **Speicher aufräumen:** Mitschnitte älter als X Tage löschen, Übersicht des Platzes je Skript (aus der [Historie](../v0-10/historie.md), Schritt 7–8) | ½ Tag | ✅ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`scripts.whisper`** und **`scripts.word`** aus [0.10](../v0-10/index.md#funktionen-als-erweiterungen) — vor 1.0 umziehen, damit das Modul ohne die großen Pakete läuft | 1 Tag | ✅ |
| **`scripts.video`**: Video-Modus und Teleprompter ([0.9](../v0-9/index.md)) als Erweiterung, nicht jeder Vertrieb filmt sich | ½ Tag | ✅ |
| **`scripts.coach`**: Rückmeldung der [KI](../../../ki/index.md) nach einem gesprochenen Durchgang (Gespräch mit dem Modell statt fester Varianten: später) | 2 Tage | ✅ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Englisch vollständig:** feste deutsche Texte in Komponenten (`ScriptVersionImport.svelte`, `WordDiff.svelte` u. a.) nach `t()`; Kopfkommentar in `messages.ts` berichtigen; Prüfung aus Core 1.3.8 grün | 1 Tag | ✅ |
| **Tests der Wege:** Teilen und Rechte (anderes Konto sieht nichts Fremdes), Fassung importieren, Lernplan über mehrere Tage (Vitest) | 1 Tag | ✅ |
| **Sicherheit:** Sicherheits-Review für Teilen und Team-Ansicht; Mitschnitte nur für den Besitzer | ½ Tag | ✅ |
| **Handy:** Übungsseiten bei 390 px am echten Gerät mit HTTPS (Core 1.1), Mikrofon und Kamera | ½ Tag | ○ |
| **Barrierefreiheit:** Übungen mit der Tastatur bedienbar, Rückmeldung nicht nur über Farbe | ½ Tag | ✅ |
| **Abschnitte in der Seitenleiste?** Seit Core 1.3.8 kann die Seitenleiste je Eintrag ein Menü, Umbenennen und Sortieren ([Menü je Eintrag](../../../../frontend/designrichtlinie.md#seitenrahmen)). Im Skript stehen dort heute die Modi, nicht die Abschnitte; Abschnitte werden im Editor umgestellt. Prüfen, ob eine Leiste der Abschnitte auf der Bearbeiten-Seite hilft (Springen, Umbenennen, Ziehen) — erst bauen, wenn der Editor dafür umgebaut wird | ¼ Tag Prüfung | ○ |
| **Doku für Nutzer:** „Erstes Skript in 5 Minuten“, Lernplan erklärt, Fragen und Antworten | ½ Tag | ✅ |
| **Sicherung und Rückspielen** mit geteilten Skripten und Mitschnitten geprüft | ¼ Tag | ✅ |

**Aufwand bis 1.0:** etwa 2½ Wochen (ohne 0.9 und 0.10).

**Fertig, wenn** ein Team ein gemeinsames Skript lernt, die Leitung sieht, wer es kann, alles
auf Englisch bedienbar ist und die Kriterien unter [Weg zu 1.0](../../../weg-zu-1-0.md#kriterien-für-10)
erfüllt sind.

## Stand am 29.10.2026

Gebaut als [0.13](../v0-13/index.md). Je Punkt:

- ✅ **`scripts.video`:** **Erledigt:** Modus „Teleprompter“ am Skript (`/scripts/<id>/video`): Tempo in
  Wörtern pro Minute, Schrift, Spiegeln, Tastatur (Leertaste, Pfeile, Pos1, + −, M), Aufnahme mit der
  Kamera erst nach Zustimmung, lokal bis zum Hochladen in die eigenen Aufnahmen, Abspielen in der Liste.
  Test „aus heißt aus“ (Vitest): ohne die Erweiterung kein Modus, die Hülle sperrt die Seite. Hochformat
  am iPhone, `facingMode` und Takes je Abschnitt aus [0.9](../v0-9/index.md) prüfen wir mit dem Gerät.
- ✅ **`scripts.coach`:** **Erledigt:** Knopf „Rückmeldung vom Coach“ unter der Auswertung der
  Sprechübung (Platz `scripts.run.feedback`). Der Server fasst den Wortvergleich zusammen (ungefähr
  erkannt, ausgelassene Stellen, zusätzliche Wörter, Tempo) und fragt die KI über ihre Verbindung
  (`modules/ki/public`, `complete`); nie Ton. Recht `ki.chat`, Bremse 3/Minute und 40/Tag, nur Sitzung.
  Ohne KI-Modul wird die Erweiterung nicht geladen. Test „aus heißt aus“ (pytest und Vitest). Ein
  Gespräch, in dem die KI den Kunden spielt, bleibt ein späterer Schritt.
- ✅ **Barrierefreiheit:** **Erledigt:** axe über neun Seiten mit Demo-Daten ohne kritische und ernste
  Funde, Durchgang nur mit der Tastatur durch alle Übungen — Ergebnis und Behebungen in
  [0.13](../v0-13/index.md#barrierefreiheit-axe-und-tastatur-29102026).
- ✅ **Demo-Daten (0.11.1):** **Erledigt:** seit Core 1.3.7 angemeldet; jetzt mit geteiltem Skript und
  Lernstand für beide Konten, mit `scale` viele Skripte für den Leistungstest.
- ✅ **Kleine Lücken:** **Erledigt:** die Karte des Besitzers zeigt „Geteilt mit …“; der Tooltip im
  Teilen-Dialog geht nicht mehr von selbst auf.
- ✅ **Sicherheit:** **Erledigt:** Review der neuen Wege, siehe [0.13](../v0-13/index.md#sicherheits-review-vom-29102026).
- ○ **Handy:** offen — Prüfung am echten Gerät mit HTTPS, Mikrofon und Kamera (Bildschirmfotos bei
  390 px sind geprüft).
- ✅ **PostgreSQL:** **Erledigt (29.10.2026):** `npm run test:postgres` ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#prüfen-auf-postgresql-und-gegen-einen-mailserver)) —
  `migrate` von leer, Upgrade von v1.3.1-beta.2 mit Demo-Skripten und der volle pytest-Lauf auf
  PostgreSQL 17; die Migrationen von Skript liefen ohne Fund.

**Bis 1.0 fehlt noch:** nur die Prüfung am echten Handy (HTTPS, Mikrofon, Kamera); dann `npm run reife -- scripts`.

## Stand am 28.10.2026

Gebaut als [0.12](../v0-12/index.md). Je Punkt:

- ✅ **Teilen:** **Erledigt:** Core-Baustein „Teilen mit Gruppen“ ([1.3.8](../../../../roadmap/v1-3-8/index.md#teilen-mit-gruppen)):
  `scripts` ist teilbar, Abschnitte, Zweige und Fassungen folgen dem Skript. Freigeben am Skript
  (Symbol „Teilen“ in der Kopfzeile und im Menü der Karte) für Gruppen, in denen man ist; Löschen
  und Teilen bleiben beim Besitzer. Lernstand, Versuche, Durchgänge, Aufnahmen und der Stand am
  ganzen Skript (`script_learning`: Kette, gemeistert, Meisterprüfung) bleiben je Konto. Was ein
  Mitglied mit „Bearbeiten“ anlegt, gehört dem Besitzer. Neue Fassung (Word-Import) gilt für alle.
- ✅ **Lernstand des Teams:** **Erledigt:** Seite `/scripts/team` (in der Seitenleiste nur mit dem
  Recht `scripts.team`), Endpunkt `/api/scripts/team`: je geteiltem Skript die Mitglieder der
  Gruppen mit Anteil, gemeistert, fällig, Durchgängen, zuletzt geübt — nur Zahlen.
- ✅ **Vorlagen:** **Erledigt:** „Neues Skript → Aus Vorlage“ mit Kaltakquise, Rückruf, Einwände
  (Deutsch und Englisch, `lib/templates.ts`) und eigenen Vorlagen („Als Vorlage speichern“ kopiert
  ein Skript mit `is_template`). Ansicht „Vorlagen“ in der Liste.
- ✅ **Suche und Ordner:** **Erledigt:** Suche in Titel, Beschreibung, Tags und (am Server) im Text
  der Abschnitte; Tags als Filter; Ansichten Alle, Mit mir geteilt, Archiv, Vorlagen;
  „Archivieren“ statt Löschen (Löschen nur im Archiv). Dazu Treffer in der Suche über alle Module
  (⌘K, `register_search`).
- ✅ **Erinnerung:** **Erledigt:** Zeitplan `scripts.reminder` legt einmal am Tag (ab 8 Uhr) eine
  Meldung in der Glocke an, wenn in begonnenen Skripten etwas fällig ist; Schalter in den
  Einstellungen. Die Meldungen sind neu im Core ([1.3.8](../../../../roadmap/v1-3-8/index.md#meldungen-an-konten)).
- ✅ **Speicher aufräumen:** **Erledigt:** Einstellungen → Aufnahmen: Platz je Skript, Frist in
  Tagen (Zeitplan `scripts.cleanup`, täglich) und „Jetzt löschen“.
- ✅ **`scripts.whisper`, `scripts.word`:** **Erledigt:** Erkennung auf dem Gerät und Word (.docx
  lesen, neue Fassung, Export) sind Erweiterungen mit Plätzen im Modul (`localRecognition`,
  `documentFormats` in `public/`); das Modul braucht `@huggingface/transformers`, `jszip` und
  `@xmldom/xmldom` nicht mehr und liest ohne Word Text (.md, .txt). Test „aus heißt aus“ je
  Erweiterung (Vitest). Schalter unter Einstellungen → Skript üben (Administratoren).
- ○ **`scripts.video`:** offen — Video-Modus und Teleprompter aus [0.9](../v0-9/index.md) sind noch
  nicht gebaut; der Mitschnitt mit Kamera steckt heute in der Sprechübung.
- ○ **`scripts.coach`:** offen — braucht die [KI](../../../ki/index.md).
- ✅ **Englisch:** **Erledigt:** letzte feste Texte (Fortschritt, Wortvergleich, Notizdialog,
  Vorgabe-Antwort) nach `t()`, Kopfkommentar in `messages.ts` berichtigt, Zähler der Sicherung
  übersetzt. Die Prüfung `core/tools/check-i18n.mjs` (Core 1.3.8) läuft in `npm run check`.
- ✅ **Tests der Wege:** **Erledigt:** `test_sharing.py` (anderes Konto sieht nichts Fremdes,
  lesen/bearbeiten, Lernstand je Konto, Aufnahmen, Sicherung des Mitglieds), `test_team.py`
  (Team, Platz, Aufräumen, Erinnerung, Suche, 500 Skripte), Vitest für Vorlagen, Kopien, Suche,
  Lernplan über mehrere Tage, Erweiterungen.
- ✅ **Sicherheit:** **Erledigt:** Review der neuen Wege (Teilen, Team, Meldungen, Suche) entlang
  [Sicherheit](../../../../konzept/sicherheit.md); alle neuen Endpunkte im Sicherheitsvertrag,
  `/api/shares`, `/api/notifications` nur mit Sitzung. Ein Fund behoben mit Test (Zweig an einem
  Abschnitt eines nur lesbaren Skripts). Mitschnitte sieht nur, wer sie machte.
- 🚧 **Barrierefreiheit:** Wortvergleich mit Formen und Text für Bildschirmleser, Ladezustände mit
  `role="status"`, Bedienelemente als Knöpfe mit Beschriftung. Offen: axe-Prüfung der Seiten
  (Core 1.3.8, „Barrierefreiheit prüfen“) und ein Durchgang nur mit der Tastatur durch alle Übungen.
- ○ **Handy:** Bildschirmfotos bei 390 px geprüft; offen: am echten Gerät mit HTTPS, Mikrofon und
  Kamera.
- ✅ **Doku für Nutzer:** **Erledigt:** [So geht’s](../../hilfe.md) — erstes Skript in 5 Minuten,
  Lernplan, im Team, Fragen und Antworten; über „?“ je Seite erreichbar.
- ✅ **Sicherung:** **Erledigt:** Die Sicherung eines Mitglieds bringt seinen Lernstand an
  geteilten Skripten zurück (solange die Freigabe besteht); das Skript selbst steht in der
  Sicherung des Besitzers, `script_learning` ist neu darin.

**Bis 1.0 fehlte am 28.10.:** `scripts.video` (mit 0.9), `scripts.coach`, axe-Prüfung und Tastatur-Durchgang,
Prüfung am Handy, Demo-Daten (0.11.1), Prüfung der Migrationen auf PostgreSQL, ein Durchlauf mit
Sicherheits-Review, und die Reife-Prüfung aus Core 1.3.8 — Stand dazu oben.

**Entschieden beim Bauen:** Teilen geht an Gruppen, nicht an einzelne Konten (die Liste der Konten
sieht nur ein Administrator). Wer bearbeiten darf, darf auch archivieren; löschen und teilen nur der
Besitzer. Die Erinnerung kommt nur für Skripte, die man schon zu üben begonnen hat.

