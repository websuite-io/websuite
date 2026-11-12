# Automationen 1.0 — Regeln, denen man vertraut

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Dienstkonten statt Admin-Schlüssel). Davor
schließen [0.3](../v0-3/index.md) (eigene Regeln, Activepieces) und [0.5](../v0-5/index.md) (Frappe) ab.

**Heute (0.5):** Katalog von Vorlagen in n8n oder Activepieces, ein/aus, aktualisieren ohne zu
überschreiben, Läufe; eigene Regeln als Formular (Ereignis oder Zeitplan → Mail, Webhook,
Werkzeug); Frappe als Auslöser und Ziel; 67 Tests, keine im Frontend. Es fehlt, was man braucht,
wenn eine Regel nachts schiefgeht.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Fehler melden und wiederholen:** fehlgeschlagener Lauf → Meldung an die Verantwortlichen, Wiederholen mit Abstand, „erneut ausführen“ am Lauf | 1½ Tage | ○ |
| **Testlauf:** Regel mit einem echten oder erfundenen Ereignis probieren, ohne dass etwas nach außen geht | 1 Tag | ○ |
| **Läufe filtern und suchen** (Regel, Erfolg, Zeitraum), Aufbewahrung einstellbar | ½ Tag | ○ |
| **Regeln mitnehmen:** als YAML exportieren und einspielen (passt zu [Core 1.3.4](../../../../roadmap/v1-3-4/index.md)) | 1 Tag | ○ |
| **Verlauf je Regel:** wer hat wann was geändert, alte Fassung wiederherstellen | 1 Tag | ○ |
| **Recht „Automationen: eigene Regeln“** für Teamleitungen, beschränkt auf Ereignisse ihrer Module | 1 Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| `n8n`, `activepieces`, `frappe` (gibt es); **Windmill** bleibt offen ([0.4](../../index.md#später-windmill-als-zweite-erweiterung)) | — | — |
| **Mehr Vorlagen** für Projekte, Leistungen (Fristen), Webseiten (Ausfall) — kommen mit den Modulen | 1 Tag | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Dienstkonto „Automationen“** statt Schlüssel eines Administrators für n8n/Activepieces, mit genau den Rechten der Vorlagen — Baustein aus Core 1.3.8 | 1 Tag | ✅ (7.11.2026): Schlüssel für das Dienstkonto, Zugang zu den Modulen aus `needs` der Vorlage ([Dienstkonten](../../../../roadmap/v1-3-8/index.md#dienstkonten)) |
| **Sicherheit:** Regeln können nichts, was ihr Ersteller nicht darf (gleiche Prüfung wie API); Webhooks nur über `outbound`; Review | 1 Tag | ○ |
| **Auswahlen aus Frappe** (`meta/doctypes`, `meta/fields`) nach denselben Regeln wie Auslöser und Aktionen einschränken — zur Entscheidung (gefunden 30.10.2026) | ¼ Tag | ○ |
| **Tests im Frontend** für den Regel-Editor (Bedingungen, Platzhalter) | 1 Tag | ○ |
| **Aus heißt aus** für alle drei Erweiterungen mit Zeitplänen und Webhooks belegt | ½ Tag | ○ |
| **Handy:** Liste und Läufe bei 390 px; Editor erst ab Tablet | ¼ Tag | ○ |
| **Doku für Nutzer:** „Erste Regel“, Liste der Ereignisse je Modul (aus dem Katalog erzeugt) | 1 Tag | ○ |

**Aufwand bis 1.0:** etwa 2½ Wochen.

**Fertig, wenn** eine fehlgeschlagene Regel gemeldet und wiederholt wird, Regeln sich testen und
übertragen lassen und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
