# Links und Apps: hinzufügen, öffnen, suchen

**Stand:** ✅ gebaut am 24. Oktober 2026, gewünscht am selben Tag. Gehört zu [Core 1.3.1](index.md).

Module, Apps und Links an einer Stelle: alles lässt sich über die **Suche** finden, ein Link
landet immer in der Datenbank, und überall öffnet ein Klick die Webseite, nur das
Fenster-Symbol ein Fenster.

## Heute

| Was | Stand am 24.10.2026 |
|---|---|
| Links in der Datenbank | `LinkedApp` (Name, Adresse, Symbol, „im Fenster“), anlegen nur Administratoren unter Einstellungen → Module und Apps |
| „Link hinzufügen“ im Dashboard | legt nur eine Kachel `dashboard.link` mit eigener Adresse ab — kein Eintrag in der Datenbank |
| Plus im App-Menü | führt in den Store |
| Einstellungen | Name, Symbol, Logo änderbar; Adresse und „im Fenster“ nicht |
| Suche | App-Menü: „App suchen …“ nach Namen; ⌘K im Dashboard: Module, Seiten, Widgets — ohne Apps und Links |
| Öffnen | mit „im Fenster“ öffnet schon der Klick ein Fenster; das Fenster-Symbol zeigen nicht alle Stellen |
| Logo | Symbol aus der Liste oder hochgeladenes Logo; Favicon nur bei den Server-Apps von Libre Workspace |

## Entscheidungen (24.10.2026)

- **Wer:** Administratoren legen Links für alle an, jedes Konto zusätzlich eigene, die nur es
  sieht.
- **Alte Link-Kacheln** im Dashboard werden übernommen: beim Laden wird jede zu einem eigenen
  Link ihres Kontos, die Kachel zeigt danach auf ihn.
- **Öffnen:** Klick auf Kachel oder Eintrag öffnet die Webseite in einem neuen Tab. Nur das
  Fenster-Symbol öffnet ein Fenster. „Im Fenster öffnen“ ist von Haus aus an und lässt sich je
  Link abschalten — dann gibt es kein Fenster-Symbol.
- **Logo:** das Favicon der Seite, geholt beim Anlegen und beim Ändern der Adresse. Ein eigenes
  Logo (Einstellungen) geht vor.

## Ob eine Seite im Fenster laufen darf

Eine Seite verbietet das Einbetten in den Kopfzeilen ihrer Antwort: `X-Frame-Options` (`DENY`,
`SAMEORIGIN`) oder `Content-Security-Policy: frame-ancestors …`. Der Server ruft die Adresse
beim Anlegen einmal ab (Umleitungen folgend, jede Station nur ins Internet — `public_only`, wie
die Webseiten-Prüfung) und vergleicht mit der Adresse der WebSuite. Verbietet sie es, zeigt der
Dialog das, und „Im Fenster öffnen“ ist aus. Von Hand lässt es sich wieder einschalten: manche
Seiten verbieten es erst per JavaScript oder nur auf der Anmeldeseite.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| `LinkedApp`: Besitzer (leer = für alle), Favicon, Ergebnis der Prüfung; „im Fenster“ von Haus aus an | Stunden | ✅ |
| Prüfung und Favicon (`platform/link_probe.py`), `POST /api/apps/links/check` für den Dialog | ½ Tag | ✅ |
| `/api/apps`: eigene und gemeinsame Links; anlegen jedes Konto, für alle nur Administratoren; ändern und löschen nur, was man darf | Stunden | ✅ |
| Dialog „Link hinzufügen“: Name, Adresse, Prüfung, Fenster an/aus, für alle (Administratoren) | Stunden | ✅ |
| Plus im App-Menü und „Hinzufügen“ im Dashboard: dasselbe Menü (Link hinzufügen, App installieren …) | Stunden | ✅ |
| Öffnen: Klick → Tab, Fenster-Symbol → Fenster, überall (App-Menü, Kacheln, Suche) | Stunden | ✅ |
| Einstellungen → Module und Apps: Adresse und Fenster nachträglich ändern | Stunden | ✅ |
| Alte Link-Kacheln übernehmen | Stunden | ✅ |
| „Suche“ statt „App suchen“: Module, Apps und Links im App-Menü und unter ⌘K | Stunden | ✅ |

✅ **Erledigt** (24.10.2026):

- Backend: `LinkedApp` mit `owner`, `frameable`, `frame_detail`, `favicon` (Migration `0014`);
  `platform/link_probe.py`; `/api/apps/links` (anlegen jedes Konto, `shared` nur Administratoren,
  ändern und löschen nach `may_change`), `/links/check`, `/links/{id}/favicon` (nur Bild,
  `sandbox`). Im Sicherheitsvertrag unter `TEAM` mit Grund.
- Oberfläche: `LinkAppDialog` (anlegen und bearbeiten, Prüfung beim Tippen), `LinksSettings`
  (Einstellungen → Module und Apps → Links, für jedes Konto), Plus im App-Menü als Menü
  „Hinzufügen“, „Link hinzufügen“ im Dashboard legt einen Link und eine App-Kachel an,
  `windowable()` statt `openInWindow()`: Klick → Tab, Fenster-Symbol → Fenster (App-Menü,
  Kacheln, Raster „Apps“), ⌘K findet Apps und Links, die Suche im App-Menü auch nach Adresse.
- Übernahme alter Link-Kacheln: `modules/dashboard/frontend/lib/links.ts` (`adoptLinks`).
- Tests: `platform/test_links.py`, `test_apps.py`, `dashboard/frontend/lib/links.test.ts`.
  Im Browser geprüft (hell/dunkel, 390 und 1280 px): GitHub meldet „erlaubt kein Fenster“
  (`frame-ancestors 'none'`), example.com „erlaubt ein Fenster“; Link über das App-Menü
  angelegt, mit Fenster-Symbol im App-Menü, in der Suche und unter Einstellungen.

