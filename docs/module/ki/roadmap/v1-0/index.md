# KI 1.0 — mit Grenzen und Wissen

**Status:** 🚧 in Arbeit. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Aufbewahrungsfristen, Prüfung der Sprachen).
Davor schließen [0.1](../v0-1/index.md) bis [0.4](../v0-4/index.md) ab — gebaut, aber keine davon
als fertig abgenommen.

**Heute (0.4):** Chat in vier Größen, Unterhaltungen je Konto, eigene Verbindung oder
Gateway von Libre Workspace, Vorschläge an Textfeldern, Antworten im Kunden-Portal mit Freigabe,
Werkzeuge der MCP-Verbindungen mit Bestätigung; 63 Tests. Bleibt bewusst länger Beta: Kosten,
Datenschutz und Qualität der Antworten brauchen Erfahrung aus dem Betrieb.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Grenzen und Verbrauch:** Anfragen und Token (wenn der Dienst sie meldet) je Konto und Tag, gezählt in der Datenbank (`KiUsage`, nicht im Zwischenspeicher je Prozess); Grenze als Vorgabe und je Konto, unter KI → Einstellungen „Verbrauch“ heute und in sieben Tagen. Zählt Chat, jede Runde mit Werkzeugen, Vorschläge, Antworten im Kunden-Portal und Aufgaben im Hintergrund (`backend/limits.py`, Tests `test_limits.py`). **Erledigt:** 30.10.2026 | 1½ Tage | ✅ |
| **Grenzen je Gruppe und Monat:** Token bzw. Kosten je Gruppe im Monat, Warnung bei 80 %, Bericht für den Administrator | 1 Tag | ○ |
| **Wissen:** Antworten aus freigegebenen Quellen (Doku, Wissen des Portals, Dateien aus Nextcloud) mit Quellenangabe – über [Wissen in Learn](../../../learn/wissen.md) und die eigenen Werkzeuge im Chat (Core 1.3.11) | 4 Tage | ○ |
| **Eigene Werkzeuge im Chat:** Quelle „WebSuite“ mit den Werkzeugen der Module, Rechte wie `/mcp`, Änderndes nach Bestätigung, danach fremde Werkzeuge nur mit Klick (Core `local_tools.py`) | ½ Tag | ✅ (8.11.2026) |
| **Dateien und Bilder im Chat** (wenn das Modell es kann) | 1 Tag | ○ |
| **Vorlagen für Aufträge:** gespeicherte Anweisungen („Antwort freundlich kürzen“), je Konto und für alle | 1 Tag | ○ |
| **Bewertung:** Daumen hoch/runter an Antworten und Vorschlägen, Auswertung für den Administrator | ½ Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`ki.libreworkspace`** (gibt es) | — | ✅ vorhanden |
| ~~`ki.wissen`~~ – der Index (Volltext, Vektoren) und die Quellen gehören seit 8.11.2026 zu [Learn](../../../learn/wissen.md) (Wissen); die KI fragt ihn über die Werkzeuge `wissen_suchen`/`wissen_lesen` | – | → Learn 0.2/0.3 |
| **`ki.lokal`**: Ollama auf dem eigenen Server finden und verbinden | 1 Tag | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Datenschutz:** Aufbewahrungsfrist für Unterhaltungen, Löschen nach Frist, Hinweis, wohin Daten gehen (je Anbieter) | 1 Tag | ○ |
| **Sicherheit:** Prompt-Injection über Werkzeuge und Portal geprüft (fremde Daten können keine Werkzeuge auslösen), Sicherheits-Review — Review am 30.10.2026: die Bremse zählt in der Datenbank (Löschen setzt sie nicht zurück), Nachrichten schreibt nur `/api/ki` (über `/api/db` nur lesen, nur Fragen und Antworten gehen an den Dienst), wartende Werkzeuge zeigen ihre Argumente ganz, nach dem Ergebnis eines Werkzeugs wartet ein Aufruf an eine andere Verbindung auf Bestätigung. Dazu eine Grenze je Antwort für Verlauf und Laufzeit (siehe Tests) und neben jedem Link im Chat sein Ziel (Host wie der Browser ihn auflöst, Punycode, ohne `name@` davor; `frontend/linkTarget.ts`, Tests `linkTarget.test.ts`, `Markdown.test.ts`). **Erledigt:** 30.10.2026 | 1½ Tage | ✅ |
| **Tests:** Strom abgebrochen, Anbieter weg, Grenze erreicht; Werkzeuge nur mit Recht des Kontos — abgebrochen, Anbieter weg, Bremse und Werkzeuge mit Recht gibt es seit 0.1/0.4. Neu: Gesamtgrenze je Antwort, unter KI → Einstellungen „Grenzen“ (Vorgaben 60 000 Zeichen Verlauf, 300 Sekunden). Ältere Nachrichten fallen weg statt dass die Frage scheitert - nie die letzte Frage, eine Runde mit Werkzeugen nur ganz; die Zeit gilt für alle Runden mit Werkzeugen und je Zeile des Dienstes (auch wenn er nur Leeres schickt). Tests `test_limits.py`, Browser-Test `ki.browser.mjs`. **Erledigt:** 30.10.2026 | 1 Tag | ✅ |
| **Leistung und Demo:** 1 000 Unterhaltungen und eine mit 400 Nachrichten öffnen sich flüssig (`npm run leistung`: Liste 6 ms, lange Unterhaltung 11 ms); Demo-Konten haben Beispiel-Unterhaltungen, ohne die Bremse auszulösen. **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Suche über alle Module:** die eigenen Unterhaltungen nach Titel in der Suche der Kopfzeile — nur eigene, nur mit dem Recht `ki.chat`, nur aus der Sitzung wie `/api/ki` (`backend/search.py`, Tests `test_search.py`). **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Handy und Barrierefreiheit:** Chat bei 390 px, Ansage neuer Antworten für Bildschirmleser | ½ Tag | ○ |
| **Doku für Nutzer:** was die KI sieht und was nicht, wie man Vorschläge nutzt | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 3½ Wochen nach dem Abschluss von 0.1–0.4.

**Fertig, wenn** der Administrator Kosten begrenzen und Verbrauch sehen kann (je Konto und Tag: erledigt), Antworten Quellen
nennen und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
