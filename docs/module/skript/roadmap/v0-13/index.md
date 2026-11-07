# Skript 0.13 — Video, Coach, Barrierefreiheit (Zwischenstand zu 1.0)

**Status:** ✅ fertig (29. Oktober 2026), Beta. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md)
(Seiten von Erweiterungen an einem Datensatz, Teilen mit Gruppen); `scripts.coach` braucht dazu die
[KI](../../../ki/index.md) 0.3 oder neuer.

0.13 ist der zweite Teil des Plans für [1.0](../v1-0/index.md), nach [0.12](../v0-12/index.md). Eine
Zwischenversion statt 1.0, weil zwei Kriterien aus dem [Weg zu 1.0](../../../weg-zu-1-0.md#kriterien-für-10)
nur mit Gerät und Server zu prüfen sind: die Übungen am echten Handy mit HTTPS, Mikrofon und Kamera, und
die Migrationen auf PostgreSQL (hier lief kein Docker). Deshalb weiter `"stage": "beta"`.

## Neu in dieser Version

- **Neu:** **Teleprompter:** Am Skript gibt es den Modus „Teleprompter“: Der Text läuft im Tempo, das du in Wörtern pro Minute einstellst, mit großer Schrift und auf Wunsch gespiegelt. Leertaste startet und hält an, die Pfeiltasten ändern Tempo und Stelle.
- **Neu:** **Aufnahme mit der Kamera:** Beim Teleprompter nimmst du dich auf. Die Kamera geht erst an, wenn du zustimmst; die Aufnahme bleibt im Browser, bis du sie hochlädst – dann sieht sie nur du, und sie steht bei deinen Aufnahmen.
- **Neu:** **KI-Coach:** Nach einem gesprochenen Durchgang sagt dir die KI auf Knopfdruck, wo du vom Text abgewichen bist, welche Wörter undeutlich waren und was du als Nächstes üben solltest. An die KI geht nur der Wortvergleich, nie der Ton.
- **Neu:** **Geteilt auf einen Blick:** Die Karte deines Skripts zeigt, mit welchen Gruppen du es geteilt hast.
- **Neu:** **Demo mit Team:** In der Demo ist das Telefonskript mit dem Vertrieb geteilt, und beide Konten haben schon geübt – der Lernstand des Teams zeigt etwas.
- **Behoben:** **Bedienen mit der Tastatur:** Der Teilen-Dialog öffnet ohne aufspringenden Hinweis und gibt beim Schließen den Fokus an den Knopf zurück; die Tabelle im Lernstand des Teams lässt sich mit der Tastatur zur Seite rollen.
- **Behoben:** **Lesbarkeit:** Das Wort, bei dem du in der Sprechübung gerade bist, und die Zahl der Neuerungen haben genug Kontrast; der Zähler der Durchgänge und die Abschnitte beim Bearbeiten werden vorgelesen.
- **Behoben:** **Werte im Vortrag:** Prozent, Halbtöne und Tempo stehen ohne geschweifte Klammern da.
- **Behoben:** **Aufnahmen:** Die Liste nennt den Abschnitt so, wie er im Skript zählt (ab 1).

### Backend

- **Neu:** **Erweiterung `scripts.video`:** nur Frontend, Seite `/scripts/<id>/video` (`pages: ['/scripts/*/video']`); Hochladen über `/api/media/upload` wie die Sprechübung (Grenze `MAX_RECORDING_BYTES`, `upload_limit`, Platz je Skript unter Einstellungen → Aufnahmen).
- **Neu:** **Erweiterung `scripts.coach`** (`depends_on: ["ki"]`): `GET /api/scripts-coach/status`, `POST /api/scripts-coach/feedback` – nur mit Sitzung (`SESSION_ONLY`), Recht `ki.chat`, Bremse 3 je Minute und 40 am Tag, Antwort höchstens 2 500 Zeichen, nichts gespeichert.
- **Neu:** **Plätze im Modul:** `registerScriptMode` (Modi am Skript), `scripts.run.feedback` (nach dem Durchgang), `public/components.ts` (`RecordingsList`), `visible_sections()` in `public/`.
- **Neu:** **Messpunkte für den Leistungstest:** Liste, Lernstand je Skript, Suche im Text, Platz der Aufnahmen (`loadchecks.py`).
- **Geändert:** **`/api/scripts/overview`** liefert bei eigenen Skripten `shared` (die Gruppen der Freigabe); ein Mitglied erfährt sie nicht.

## Was 0.13 aus dem Plan für 1.0 enthält

| Punkt | Status |
|---|---|
| `scripts.video`: Teleprompter, Aufnahme, Abspielen | ✅ |
| `scripts.coach`: Rückmeldung aus dem Wortvergleich über die KI | ✅ |
| Barrierefreiheit: axe-Prüfung der Seiten mit Demo-Daten, Durchgang nur mit der Tastatur | ✅ |
| Demo-Daten (0.11.1) | ✅ |
| Leistungstest: Messpunkte | ✅ |
| Kleine Lücken: geteilte Karte, Tooltip im Teilen-Dialog | ✅ |
| Handy am echten Gerät mit HTTPS | ○ |
| Migrationen auf PostgreSQL | ✅ nachgeholt 29.10.2026 ([1.0](../v1-0/index.md)) |

## Barrierefreiheit: axe und Tastatur (29.10.2026)

**axe** (`npm run a11y -- <adresse> --nur scripts`, Core 1.3.8) über neun Seiten – Liste, Übersicht,
Tippen, Sprechen, Bearbeiten, Teleprompter, fällige Übung, Lernstand des Teams, Einstellungen – je hell
und dunkel bei 390 und 1280 px, mit den Demo-Skripten im Prüfkonto. Vorher: 44 kritische und 42 ernste
Funde (Abschnitte beim Bearbeiten als `listitem` ohne Liste, Kontrast des aktuellen Worts und der Zahl
„Neuerungen“, Balken der Durchgänge ohne Namen, rollende Tabelle ohne Tastatur). Nachher: keine
kritischen und ernsten Funde mehr.

**Nur mit der Tastatur** (Tab, Enter, Leertaste, Esc, Pfeile), mit Chromium und künstlicher Kamera und
Spracherkennung:

| Übung | Was geht | Behoben |
|---|---|---|
| Liste | Suche, Ansichten, jede Karte als Link, Bearbeiten und Menü je Karte | — |
| Tippen | Feld erreichbar, Tippen, Hinweise und Notiz | — |
| Sprechen | „Üben“ mit Enter starten und stoppen, jedes Wort als Knopf (von dort beginnen), Modus und Mitschnitt | Kontrast des aktuellen Worts |
| Gespräch, Kette | Varianten wählen und starten; „Kette“ gesperrt mit Hinweis | — |
| Bearbeiten | Titel, Abschnitte einfügen, verschieben, löschen, Einstieg festlegen | Abschnitte als Gruppe mit Namen |
| Teleprompter | Leertaste, ↑ ↓ Tempo, ← → Stelle, Pos1, + − Schrift, M spiegeln; Kamera, Zustimmung und Aufnahme mit Enter | — |
| Teilen | Dialog mit Enter, Fokus im Dialog, Esc schließt | Tooltip ging von selbst auf; Fokus ging nach dem Schließen verloren |
| Lernstand des Teams | Tabelle erreichbar und am Handy seitlich rollbar | Rollbereich mit Tastatur |

## Sicherheits-Review vom 29.10.2026

Geprüft entlang [Sicherheit](../../../../konzept/sicherheit.md): die neuen Endpunkte des Coachs (Sitzung,
Recht, Bremse, sichtbare Skripte über `sharing.condition`, Eingaben begrenzt, Daten zwischen Marken und
von Steuerzeichen und `<>` befreit, Antwort ohne rohes HTML, Bilder und Links), das Hochladen des
Teleprompters über denselben Weg wie die Sprechübung (Aufnahmen nur eigene – neuer Test: ein fremder
Pfad übernimmt keine fremde Aufnahme) und `shared` in der Übersicht (nur bei eigenen Skripten, Test).
`npm run security` ohne Befunde (außer bekannten leichten Meldungen in npm). Kein Fund, der eine
Behebung brauchte. **Erledigt:** 29.10.2026.

Was bis 1.0 fehlt: [Skript 1.0](../v1-0/index.md).
