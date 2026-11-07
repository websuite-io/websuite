# Dashboard 1.0 — echte Zahlen, Vorgaben für alle

**Status:** 🚧 in Arbeit — Vorgabe je Gruppe, Teilen, Tests, Sicherheit, Barrierefreiheit und Hilfe seit
[0.4](../v0-4/index.md) (30.10.2026). Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Barrierefreiheit). Davor schließen 0.2 (echte
Quellen, Vorlagen je Gruppe) und [0.3](../v0-3/index.md) (YAML, Glance-Widgets) ab; seit 30.10.2026 zählt `module.json`
0.3.0 mit `"stage": "beta"`.

**Heute (0.4.0, Beta):** Raster mit Seiten, Vorlagen zum Teilen, Vorgabe je Gruppe, Ziehen und
Tastatur, ⌘K, „Hinzufügen“, viele Widgets (Apps, Server, Deck, Kalender, RSS, Wetter …), YAML und
Glance, acht Erweiterungen mit „aus heißt aus“, Hilfe. Seit 30.10.2026 zählen Kennzahl, Verlauf
und Aktivität echt (Erweiterung `dashboard.zahlen`, Ereignisspeicher), Kalender und Dienste sagen
mit `WidgetNotice`, was fehlt, eine Seite mit 30 Widgets ist gemessen, und am Handy geht Bearbeiten
mit dem Finger ([unten](#handy)). Es fehlen nur Handtests: an einem echten Handy und an einer echten
Nextcloud. Seit 30.10.2026 gibt es `beispiele` nur auf einer Demo
(`"demo_only": true`, Core [1.3.8](../../../../roadmap/v1-3-8/index.md#erweiterungen-nur-in-der-demo)).

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Vorgabe je Gruppe:** der Administrator legt eine Startseite für eine Gruppe fest; neue Konten bekommen sie, jeder kann danach ändern und „auf Vorgabe zurücksetzen“ | 2 Tage | ✅ 0.4 — geteilte Vorlage mit `default_since` (Recht `dashboard.vorgabe`) |
| **Keine Beispielzahlen mehr:** Widgets Kennzahl, Verlauf, Aktivität aus dem Ereignisspeicher bzw. aus [KPI](../../../kpi/index.md); `beispiele` nur in der Demo | 1½ Tage | ✅ echte Widgets in der Erweiterung `dashboard.zahlen` ([unten](#echte-zahlen-aus-dem-ereignisspeicher)); ✅ `beispiele` nur in der Demo ([unten](#noch-offen)) |
| **Seite teilen:** eine Seite als Vorlage für andere Konten freigeben | 1 Tag | ✅ 0.4 — über den Baustein „Teilen“ des Core (Gruppen) |
| **Leere Zustände:** jedes Widget sagt, was fehlt (Verbindung, Recht), mit Knopf dorthin | ½ Tag | ✅ `WidgetNotice` in allen Widgets des Dashboards; seit 30.10.2026 auch Kalender (Verbindung weg, nicht freigegeben, Kalender weg, Nextcloud nicht erreichbar) und Dienste-Liste (leer, Abruf gescheitert) |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| Bestehende (`calendar`, `nextcloud`, `web`, `system`, `links`, `zitat`, `beispiele`) bleiben; neue Widgets der Module kommen mit deren Erweiterungen, nicht hier | — | — |
| **`dashboard.zahlen`:** Kennzahl, Verlauf, Aktivität mit echten Werten aus dem Ereignisspeicher | 1 Tag | ✅ 30.10.2026 |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Tests:** Zustand je Konto, Vorgabe je Gruppe, YAML-Import mit fehlerhaften Dateien (abgelehnt, nichts kaputt) | 1 Tag | ✅ 0.4 — `test_state.py`, `test_templates.py`, `yamlFormat.test.ts`, `templates.test.ts` |
| **Sicherheit:** YAML-Import nimmt nur bekannte Widgets und Felder; RSS und Wetter nur über `core.backend.outbound`; Links mit `safeHref` | ½ Tag | ✅ 0.4 — [Review](../v0-4/index.md#review), zwei Funde behoben |
| **Leistung:** Seite mit 30 Widgets lädt in unter zwei Sekunden, Widgets laden einzeln nach | ½ Tag | ✅ Browser-Test `dashboard.browser.mjs`: sichtbar fertig nach rund 0,6 s (Entwicklungsserver), untere Widgets erst beim Scrollen; Messpunkte im Leistungstest |
| **Barrierefreiheit:** Bearbeiten mit der Tastatur (gibt es) mit Ansage für Bildschirmleser | ½ Tag | ✅ 0.4 — Verschieben, Größe, Entfernen angesagt; `npm run a11y` |
| **Handy:** 2-Spalten-Raster bei 390 px, Bearbeiten am Handy | ¼ Tag | ✅ 30.10.2026 — Ziehen und Breite mit dem Finger, Rollen am Rand, Browser-Test am Touchgerät ([unten](#handy)); am echten Gerät Handtest |
| **Doku für Nutzer:** „Startseite einrichten“, Liste der Widgets | ½ Tag | ✅ 0.4 — [So geht’s](../../hilfe.md), „?“ in der Kopfzeile |

## Echte Zahlen aus dem Ereignisspeicher

✅ **Erledigt:** 30.10.2026 — neue Erweiterung `dashboard.zahlen` (Router `/api/dashboard/zahlen`).

- **Kennzahl:** wie oft ein Ereignis in den letzten 7 oder 30 Tagen geschah, Veränderung zum
  Zeitraum davor (ohne Vergleichswert „kein Vergleich“ statt einer erfundenen Prozentzahl), Verlauf
  je Tag.
- **Verlauf:** ein Ereignis je Tag über 14, 30 oder 90 Tage als Fläche, Linie oder Balken, daneben
  der Zeitraum davor. Kreis entfällt — es gibt keine echte Verteilung, die er zeigen könnte.
- **Aktivität:** was das eigene Konto in den letzten 30 Tagen getan hat, mit Titel oder Name des
  Vorgangs; zwei Arten zum selben Vorgang im selben Augenblick (Alias wie `crm.lead.created`) stehen
  einmal da.
- **Rechte:** zählbar sind nur Ereignisse der Module, die das Konto erreicht (`module_usable`), die des
  Core nur für Administratoren; gezählt wird über die Unternehmen, die das Konto sieht; nie nach
  Personen. Eine Art, die das Konto nicht sehen darf, antwortet wie eine, die es nicht gibt (404) —
  das Widget sagt dann „Diese Zahl gibt es hier nicht“.
- **Tests:** `extensions/zahlen/backend/test_api.py` (Zählen, Vergleich, Rechte, Aktivität nur eigen,
  aus heißt aus), `zahlen.test.ts`, `aus.test.ts`; Eintrag im Sicherheitsvertrag des Produkts.

Die Datenquelle ist der Ereignisspeicher des Core (`event_query`, `EventRecord`) — kein Modul wird
importiert, und kein Punkt für den Core war nötig.

## Handy

✅ **Erledigt:** 30.10.2026 — Bearbeiten mit dem Finger bei 390 px.

- **Raster:** zwei Spalten, kleine Widgets (bis 3 von 12) zu zweit, alles andere über die ganze Breite;
  nichts scrollt quer (`gridSpans` in `lib/layout.ts`).
- **Ziehen:** Griff und Ecke reagieren auf den Finger (`touch-none`); am Touchgerät sind sie größer
  (Griff 36 px, Ecke 44 px Fläche, `pointer-coarse`). Hält der Finger am oberen oder unteren Rand, rollt
  die Seite mit (`edgeScroll`), so erreicht ein Widget jede Stelle einer langen Seite. Nach dem Ziehen
  sagt ein Bildschirmleser den neuen Platz bzw. die Größe an, wie mit der Tastatur.
- **Breite am Handy:** nur halb und ganz (`resizedWidth`) — aus halb wird ganz mit der Breite eines
  mittleren Widgets (6 von 12), aus ganz wieder halb (3); so ändert ein Handgriff am Handy den Rechner so
  wenig wie möglich.
- **Kopfzeile beim Bearbeiten:** ein primärer Knopf („Fertig“), am Handy nur ein „+“ (das Menü
  „Hinzufügen“ enthält „Widget hinzufügen“); „Seiten“ hat den sichtbaren Text als Namen (axe).
- **Behoben nebenbei:** Widgets hängten sich neu ein und riefen ihre Daten doppelt ab, wenn die Registry
  ihre Widgets neu baute (neuer Stand der Module) — `WidgetShell` lädt jetzt je Typ, nicht je Objekt. Das
  machte den Leistungstest wackelig.
- **Tests:** `handy.browser.mjs` (Touchgerät 390 px: zwei Spalten, Ziehen, Breite, Rollen am Rand,
  gespeichert; axe bei 390 und 1280 px, hell und dunkel), `layout.test.ts` (Spannen, Breite, Rollen).

## Noch offen

- ✅ **`beispiele` nur in der Demo:** `"demo_only": true` in ihrer `extension.json`.
  **Erledigt:** 30.10.2026 — ohne `MODULSTACK_DEMO=1` ist sie aus und unter Einstellungen → Module
  nicht zu sehen; auf einer Demo von selbst an (Core
  [1.3.8](../../../../roadmap/v1-3-8/index.md#erweiterungen-nur-in-der-demo)).
- **Aktivität im Team:** was andere getan haben, gehört zur Auswertung nach Personen (Recht
  „KPI nach Personen“ im Modul KPI) — bewusst nicht im Dashboard.
- **Handy am echten Gerät** und **Nextcloud am echten Server** (Kalender, Deck, Dateien): Handtests in
  [Von Hand testen](../../../../websuite/testen.md#dashboard) — dafür braucht es ein Handy und eine
  Nextcloud, nicht mehr Code.

**Aufwand bis 1.0:** die Handtests (etwa ½ Tag); danach `module.json` auf 1.0.0 ohne `"stage": "beta"`.

**Fertig, wenn** neue Konten eine Startseite ihrer Gruppe bekommen, kein Widget erfundene
Zahlen zeigt und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
