# Desktop 1.0 — Fenster, auf die man sich verlässt

**Status:** ✅ fertig (30.10.2026). Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md).
Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Barrierefreiheit). Davor kam
[0.4](../v0-4/index.md) (Ladeanzeige, Fensterliste, Fenster je Konto) — mit ihr auch Tastenkürzel,
Barrierefreiheit und die Tests der Fensterlogik.

## Neu in dieser Version

- **Neu:** **Seiten, die nicht ins Fenster dürfen:** Verbietet eine fremde Seite, in einem Fenster zu laufen, steht im Fenster gleich „Im Tab öffnen“ – statt eines leeren Fensters. „Trotzdem laden“ versucht es doch.
- **Neu:** **Demo mit offenen Fenstern:** In der Demo sind beim ersten Anmelden schon Fenster offen – zwei nebeneinander angedockt, eines minimiert.
- **Geändert:** **Fensterliste:** Bildschirmleser lesen die Zahl der Fenster so vor, wie sie auf dem Knopf steht; minimierte Fenster in der Taskleiste sind besser lesbar.
- **Behoben:** **„Neu in …“ im Fenster:** Das Fenster mit den Neuerungen erscheint nicht mehr zusätzlich in einer Seite, die im Fenster läuft.

### Backend

- **Neu:** **`POST /api/desktop/frame`** (`{"url": …}` → `{"frameable": true | false | null}`): liest
  die Kopfzeilen der Seite (`HEAD`, sonst `GET` ohne Inhalt, ohne Abfrage und Anker), wertet
  `X-Frame-Options` und `frame-ancestors` aus (`link_probe.frame_verdict` des Core). Nur ins Internet
  (`public_only`, jede Umleitung neu), höchstens 3 Umleitungen, feste Frist (eigener Pool), nur mit
  Sitzung und CSRF, 60 Abrufe je Konto und Stunde, 10 Minuten je Host gemerkt; in der Demo zu.
- **Neu:** **Demo-Daten** des Desktops (`backend/demo.py`, über `register_demo_data`).
- **Neu:** **Browser-Tests** `npm run test:browser` ([Lauf](../../../../backend/entwicklung.md#browser-tests)):
  Fenster öffnen, andocken per Kürzel, neu laden, Escape gibt den Fokus zurück, Fensterliste ab 5
  Fenstern, Hinweis bei verbotenem Einbetten.
- **Geändert:** `module.json` ohne `stage` — Release.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Alles aus [0.4](../v0-4/index.md)**: Ladeanzeige, Fensterliste mit Zähler, Fenster je Konto auf dem Server | 3 Tage | ✅ |
| **Tastenkürzel:** nächstes Fenster, schließen, andocken links/rechts — mit Liste unter `?` | ½ Tag | ✅ |
| **Fehler im Fenster:** lässt sich eine Seite nicht einbetten, sofort „im Tab öffnen“ statt leerem Fenster | ¼ Tag | ✅ |

**Erledigt (Tastenkürzel, 0.4):** Alt+Umschalt mit N/P (nächstes, voriges Fenster), W
(schließen), ←/→ (andocken), ↑ (maximieren), ↓ (minimieren), M (mit den Pfeiltasten verschieben,
mit Umschalt die Größe ändern, Eingabe beendet); `?` zeigt die Übersicht, Escape schließt das
Fenster mit dem Fokus. Gelesen wird die Taste (`code`), nicht das Zeichen — so geht es auch am Mac,
wo Wahl+Umschalt Sonderzeichen schreibt. Alt+Pfeil (Zurück), Strg/Befehl (Browser) und die
Tasten der Bildschirmleser (Einfügen, Feststell, Strg+Wahl) bleiben frei; in Eingabefeldern und
bei offenem modalem Dialog gilt keines. Abschaltbar in der Übersicht, für das Konto
(`shortcuts` in `/api/desktop/windows`) — das erfüllt auch WCAG 2.1.4 für `?`. Steht der Fokus in
einer Seite im Fenster, reicht die eingebettete App Alt+Umschalt an den Desktop weiter
(`postMessage`, nur an dieselbe Herkunft). Rechnen: `frontend/lib/shortcuts.ts`.

**Erledigt (Fehler im Fenster, 30.10.2026):** entschieden für den Kopf-Abruf über den Server — eine
Liste bekannter Dienste veraltet und kennt keine eigenen. Im Browser lässt es sich nicht erkennen
(ein verbotener Rahmen meldet ebenfalls `load`); deshalb fragt `LinkWindow.svelte` beim Öffnen
`POST /api/desktop/frame` (`lib/frameCheck.ts`, je Herkunft einmal im Tab). `false`: gleich der
Hinweis mit „Im Tab öffnen“ und „Trotzdem laden“; `true` oder `null` (unbekannt): wie bisher, nach
8 s der Hinweis. Der Abruf ist eng gefasst — siehe Backend oben und das Review unten. Grenze: was
eine Seite erst per JavaScript verhindert, sieht die Prüfung nicht; gemerkt wird je Host, nicht je
Pfad.

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| Keine neuen. `desktop.support` bleibt die einzige; der Desktop selbst ist schon die Wahl (System-Modul, abschaltbar). Tastenkürzel und Fensterliste braucht jeder, der Fenster hat — sie bleiben im Modul. | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Tests der Fensterlogik:** öffnen, stapeln, minimieren, Zustand speichern und laden (Vitest), dazu ein Browser-Test des Andockens | 1 Tag | ✅ |
| **Barrierefreiheit:** Fenster als Dialog mit Fokusfalle, Rückkehr des Fokus, Taskleiste mit Tastatur, Bildschirmleser nennt den Titel | 1 Tag | ✅ |
| **Sicherheit:** fremde Seiten nur mit `safeHref`, `sandbox` des iFrames geprüft; Fensterzustand ohne Adressen fremder Konten | ¼ Tag | ✅ |
| **Handy:** 390 px, Taskleiste als Knopf, Wechsel zwischen Fenstern | ¼ Tag | ✅ |
| **Doku für Nutzer:** Seite „Mit Fenstern arbeiten“ mit den Tastenkürzeln | ¼ Tag | ✅ |
| **Review** mit dem Sicherheits-Review, Prüfungen des Core ([Reife](../../../../roadmap/v1-3-8/index.md#reife-prüfung-je-modul), [Barrierefreiheit](../../../../roadmap/v1-3-8/index.md#barrierefreiheit-prüfen)), Demo mit offenen Fenstern | ½ Tag | ✅ |

**Erledigt (Tests):** Vitest ohne Browser — Stapel, Minimieren, Maximieren und Wiederherstellen,
Ersetzen aus dem Speicher (`core/frontend/shell/windows.test.ts`), Andocken (`lib/snap.test.ts`),
Speichern und Laden über ein zweites Gerät, Bündeln der Aufrufe (`lib/persist.test.ts`), Kürzel,
Eingabefelder, Wechsel und Verschieben (`lib/shortcuts.test.ts`); pytest für
`/api/desktop/windows` (eigene Zeile, fremdes Konto, Prüfung der Adressen, Größe, abgeschaltet).
**Erledigt (Browser-Test, 30.10.2026):** der neue, optionale Lauf `npm run test:browser`
([Entwicklung](../../../../backend/entwicklung.md#browser-tests)) startet einen eigenen Server mit
Wegwerf-Datenbank; `frontend/browser/desktop.browser.mjs` prüft Fenster öffnen (am Reiter der App),
Andocken mit Alt+Umschalt+←/→ samt Speichern, Neuladen (das Fenster kommt angedockt wieder), Escape
gibt den Fokus zurück, Fensterliste erst ab 5 Fenstern mit „Alle schließen“ und den Hinweis bei
verbotenem Einbetten. Vitest: `lib/frameCheck.test.ts`; pytest: `test_frame_api.py`, `test_demo.py`.

**Erledigt (Barrierefreiheit):** jedes Fenster `role="dialog"` (nicht modal), benannt nach dem
Titel; Tab bleibt im Fenster (zwei Wächter, auch aus dem Rahmen einer Seite heraus), hinaus mit
Escape, Alt+Umschalt+N oder ↓. Kommt ein Fenster nach vorn, geht der Fokus hinein; geht es zu oder
wird minimiert, kommt er dorthin zurück, woher er kam. Kürzel sagen an, was sie taten
(`role="status"`). Verschieben und Größe ändern geht mit den Pfeiltasten (Alt+Umschalt+M).

**Erledigt (Sicherheit):** fremde Seiten nur mit `safeWebUrl`; ihr Rahmen hat `sandbox` ohne
`allow-top-navigation` — eine fremde Seite navigiert die App nicht mehr weg. Der Zustand liegt in
der Zeile des eigenen Kontos; nach einem Kontowechsel im selben Tab ersetzt der Server die Fenster
des Tabs, bevor sie gezeichnet werden. Der Server prüft Pfade, Adressen und Größe selbst.

**Erledigt (Handy, Doku):** am Handy die Fensterliste als Knopf mit Zähler, Fenster im Vollbild;
die Anleitung steht unter [So geht's: Mit Fenstern arbeiten](../../hilfe.md).

**Erledigt (Review, Prüfungen, Demo, 30.10.2026):** `npm run reife -- desktop` bereit für 1.0 (die
Prüfung zählt bei einem System-Modul ohne eigene Seiten `hilfe.md` als Nutzer-Hilfe); axe-core mit
offenen Fenstern, Fensterliste und Übersicht der Kürzel, hell und dunkel, 390 und 1280 px, ohne
schwere Funde — behoben dafür: Name des Knopfs der Fensterliste („Fenster: 3“, WCAG 2.5.3) und
Kontrast minimierter Fenster in der Taskleiste. Demo-Daten: `backend/demo.py`.

## Sicherheits-Review vom 30.10.2026

Geprüft: gespeicherte Fenster (`/api/desktop/windows`, auch was die Demo anlegt — dieselbe Prüfung
`clean_windows`), und die Einbett-Prüfung als möglicher Weg ins eigene Netz (SSRF): `public_only`
mit festgelegter Adresse je Station, Umleitungen nur auf `http(s)`, kein Inhalt gelesen, Antwort nur
ein Urteil ohne Fehlertext, nur Sitzung und CSRF, Bremse, Demo-Sperre, „aus heißt aus“ (je mit Test).
✅ Behoben, je mit Test: die Prüfung schickt Abfrage und Anker der Adresse nicht hinaus
(Einmal-Schlüssel); sie hat eine feste Gesamtfrist, auch wenn ein Dienst seine Antwort verschleppt.
**Erledigt:** 30.10.2026.

**Fertig, wenn** offene Fenster nach dem Neuladen und auf dem zweiten Gerät wieder da sind
(✅ seit 0.4), alles mit der Tastatur geht (✅) und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind (✅ 30.10.2026).
