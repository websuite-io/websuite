# Desktop 0.4 — Fenster, die man wiederfindet

**Status:** ✅ fertig (28.10.2026). Braucht Core 1.3 (Einstellungen je Konto). Ideen aus dem
Prototyp `websuite-io/openMoto-webdesk` (2024, ausgewertet am 23.10.2026) — übernommen werden nur
Ideen, kein Code: dort wird HTML aus Daten mit `innerHTML` gebaut, und Aktionen kommen als
Funktionsnamen aus der Konfiguration.

## Neu in dieser Version

- **Neu:** **Fenster bleiben:** Offene Fenster, ihre Lage und wo sie angedockt sind, merkt sich dein Konto. Nach dem Neuladen, nach einem Neustart des Browsers und auf einem zweiten Gerät sind sie wieder da.
- **Neu:** **Fensterliste:** Oben neben den Fenstern zeigt eine Zahl, wie viele offen sind. Ein Klick öffnet die Liste: jedes Fenster nach vorn holen oder schließen, „Alle schließen“ und die Tastenkürzel.
- **Neu:** **Ladeanzeige:** Ein Fenster mit einer fremden Seite zeigt einen Balken, bis die Seite da ist. Lädt sie nach einigen Sekunden nicht, bietet es „Im Tab öffnen“ an.
- **Neu:** **Tastenkürzel:** Mit Alt+Umschalt und N, P, W, den Pfeiltasten oder M wechselst, schließt, dockst und verschiebst du Fenster; `?` zeigt die Übersicht. Abschaltbar in der Übersicht, für dein Konto auf jedem Gerät.
- **Neu:** **Fenster mit der Tastatur:** Ein Fenster nimmt beim Öffnen den Fokus und gibt ihn beim Schließen zurück; Tab bleibt im Fenster, Escape schließt es. Bildschirmleser nennen den Titel und sagen an, was ein Kürzel getan hat.
- **Geändert:** **Fremde Seiten im Fenster** können die App nicht mehr wegnavigieren.

### Backend

- **Neu:** **`/api/desktop/windows`** (`GET`/`PUT`): die Fenster des Kontos in den Einstellungen des
  Moduls (`ModuleSettings`, Zeile `desktop`) — geprüft wie eine Eingabe: eine Seite der App nur als
  Pfad, eine fremde Seite nur mit `https://`/`http://`, höchstens 30 Fenster und 64 KB.

| Punkt | Aufwand | Status |
|---|---|---|
| **Ladeanzeige im Fenster einer fremden Seite** (`LinkWindow.svelte`): Balken, bis `onload` kommt; kommt nach einigen Sekunden nichts, der Hinweis „Seite lässt sich vielleicht nicht einbetten – im Tab öffnen“ mit Knopf | unter 1 Tag | ✅ |
| **Fensterliste mit Zähler** in der Kopfzeile („Fenster (3)“): jedes Fenster mit Schließen, dazu „Alle schließen“ — übersichtlicher als die Taskleiste auf schmalen Bildschirmen und bei vielen Fenstern | unter 1 Tag | ✅ |
| **Fenster bleiben über Neustarts des Browsers und auf anderen Geräten**: Lage und offene Fenster je Konto auf dem Server (Einstellungen je Konto), nicht nur in `sessionStorage` des Tabs | 1–2 Tage | ✅ |
| Vorgezogen aus [1.0](../v1-0/index.md): Tastenkürzel, Fenster barrierefrei, Tests der Fensterlogik, `sandbox` | — | ✅ |

**Erledigt:**

- **Ladeanzeige:** `Progress` des Core über dem Rahmen; nach 8 s ein Kasten mit „Weiter warten“ und
  „Im Tab öffnen“. Früher geht es nicht: ob ein Dienst das Einrahmen verbietet (X-Frame-Options,
  `frame-ancestors`), verrät der Browser keinem Skript — auch ein verbotener Rahmen meldet `load`.
  Eine Prüfung über den Server wäre ein Abruf fremder Adressen und bleibt deshalb weg.
- **Fensterliste:** in der Taskleiste (`Taskbar.svelte`), am Handy der bisherige Knopf mit Zähler.
  Gewählt aus der Liste geht der Fokus ins Fenster, nicht zurück an den Knopf.
- **Fenster je Konto:** `lib/desktopState.svelte.ts` lädt beim ersten Zeichnen
  `/api/desktop/windows` und ersetzt damit, was der Tab hatte (`windowManager.replace`, neu im
  Core); bis dahin zeigt der Desktop keine Fenster, so sieht nach einem Kontowechsel im selben Tab
  niemand die Fenster des vorigen Kontos. Änderungen gehen nach 0,8 s Ruhe zurück (`Saver` in
  `lib/persist.ts`), beim Verlassen der Seite sofort mit `keepalive`. Was der Server ablehnen würde,
  bleibt im Tab. Zwei Tabs schreiben in dieselbe Zeile, der letzte gewinnt. Eine eigene Tabelle
  braucht es nicht; die Zeile ist in der Sicherung (`module_settings`).

Bleibt offen für 1.0: siehe [Desktop 1.0](../v1-0/index.md).

## Sicherheits-Review vom 28.10.2026

✅ Behoben, je mit Test: Fenster für Seiten nehmen nur Pfade der App (auch aus gespeicherten
Fenstern, im Browser und am Server); zeigt eine Adresse auf die App selbst, öffnet sie das Fenster für
Seiten, und der Rahmen für fremde Seiten gibt ihr nie `allow-same-origin` (`lib/sandbox.ts`). Die
Link-Kachel des Dashboards prüft ihre Adresse ebenso. **Erledigt:** 28.10.2026.

