# Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026, als Grundsatz für alle Module: WebSuite wird für jeden Kunden
angepasst und soll trotzdem viel können. Deshalb wird eine Funktion, die nicht jeder braucht,
als **Erweiterung** ihres Moduls gebaut. Der Kunde schaltet sie **in den Einstellungen des
Moduls** ab oder an, ohne dass ein Entwickler etwas tun muss.

## Grundsatz

- **Das Modul ist der Core einer Aufgabe, Erweiterungen sind seine Wahlmöglichkeiten.** Was ein
  Modul ausmacht, gehört ins Modul: beim CRM Leads, Organisationen, Kontakte. Was man
  dazuschalten kann, wird eine Erweiterung: ein Abgleich mit Frappe CRM, ein Programm für
  Automationen, ein Widget. Im Zweifel ist es eine Erweiterung.
- **Erweiterungen kommen mit ihrem Modul.** Sie liegen im Ordner des Moduls
  (`modules/<modul>/extensions/<name>/`), stecken im selben Paket und kommen mit jedem Update.
  Einzeln installieren muss man sie nicht.
- **Geschaltet wird im Modul.** Die Einstellungsseite des Moduls zeigt seine Erweiterungen mit
  Schalter (`ModuleExtensions.svelte`). Der Store zeigt nur Module und Apps und nennt beim Modul,
  welche Erweiterungen es mitbringt.
- **Aus heißt aus.** Eine abgeschaltete Erweiterung hat keine Seiten, Knöpfe, Einstellungen,
  Router, Abgleiche, Aufgaben, Ereignis-Empfänger, Abonnements oder MCP-Werkzeuge. Ihre Daten
  bleiben, und Wiedereinschalten bringt alles zurück, ohne Neustart. Die eine Ausnahme ist das
  [Aufräumen](#aufräumen-auch-wenn-sie-aus-ist): Wird etwas endgültig gelöscht, gehen ihre Dateien mit.
- **Das Modul läuft ohne seine Erweiterungen.** Der Modulcode importiert nie aus ihnen. Er bietet
  ihnen Plätze an (`<Contributions name="crm.settings" />`, Anbieter, Ereignisse), und füllt sie
  keiner, bleibt der Platz leer.

## Aufräumen, auch wenn sie aus ist

„Aus heißt aus“ hat eine Ausnahme, und nur diese: Löscht jemand eine Organisation endgültig (aus dem
Papierkorb), gehen per Kaskade auch die Gespräche oder Bausteine daran — und deren Dateien müssen von
der Platte. Liefe der Empfänger, der sie löscht, nur bei „an“, blieben bei abgeschalteter Erweiterung
Dateien zu Gelöschtem liegen. Gelöschtes muss aber weg (Datenschutz).

Darum gibt es `connect_receiver(post_delete, empfänger, module="<modul>.<name>", dispatch_uid=…,
cleanup=True)`: Der Empfänger läuft auch, wenn die Erweiterung oder ihr Modul aus ist — solange das
Modul installiert ist (`state.is_installed`). Für ihn gilt streng:

- **Nur aufräumen:** Er löscht Dateien oder Zeilen, die zu einer gerade endgültig gelöschten Zeile der
  Erweiterung gehören — sonst nichts.
- **Keine Funktion, keine Wirkung nach außen:** keine Mails, kein Netz (auch nicht Nextcloud), keine
  Ereignisse, Webhooks oder Meldungen, nichts Neues anlegen.
- **Nur an `pre_delete`/`post_delete`.** `test_receivers.py` lässt jedes `cleanup=True` an einem
  anderen Signal scheitern.

Heute so verbunden: `crm.gespraeche` (lokale Dateien der Gespräche) und `projekte.bausteine` (Dateien
der Bausteine). Der Test „aus heißt aus“ zeigt dann beides: die Erweiterung ist zu, ihr Aufräumen
läuft (`test_aus_organisation_endgueltig_geloescht_dateien_weg`).

## Wo was steht

| Was | Wo |
|---|---|
| Schalter für den Kunden | Einstellungsseite des Moduls (`settingsHref` in `module.ts`), Abschnitt „Erweiterungen“ |
| Überblick für den Administrator | Einstellungen → Module: „2 von 3 Erweiterungen an“ mit Verweis; ohne Einstellungsseite (etwa das Dashboard) die Schalter dort |
| Zustand | `DATA_DIR/modules.json` → `disabled` mit `<modul>.<name>`; nicht genannt heißt an |
| Im Store | nur das Modul, mit „Erweiterungen: …“ in der Detailansicht |
| Im Paket | `npm run pack -- <modul>` packt `extensions/` mit ein; ein Update ersetzt, was das Paket mitbringt, und lässt von Hand Hochgeladenes stehen |

## Eine Erweiterung bauen

Aufbau und Laden stehen unter [Ordnerstruktur → Erweiterungen](../ordnerstruktur.md#erweiterungen)
und [Module im Frontend](../frontend/module.md). Beim Bauen gilt:

1. **Anmelden mit der eigenen Kennung `<modul>.<name>`.** Router, Zeitpläne, Verbindungsarten,
   Anbieter, Abonnements (`events.subscribe(..., module=...)`) und MCP-Werkzeuge tragen die
   Kennung der Erweiterung, nicht die des Moduls. Nur dann sperrt der Core sie, wenn sie aus ist
   (`is_enabled`, Tür `ModuleGateMiddleware`, Ereignisse, Zeitpläne, MCP).
2. **Signale über `connect_receiver`.** `ready()` verbindet immer; `connect_receiver(signal,
   empfänger, module="<modul>.<name>", dispatch_uid=…)` lässt den Empfänger nur laufen, solange
   die Erweiterung an ist. Ein direktes `.connect(` in `apps.py` lässt `test_receivers.py`
   scheitern. Nur ein Empfänger, der aufräumt, bekommt `cleanup=True` (siehe unten).
3. **Im Frontend über Beiträge.** `frontend/extension.ts` meldet sich mit `extends: '<modul>'` an
   und trägt über Plätze des Moduls bei. Die Registry zeigt sie nur, solange sie an ist.
4. **Einstellungen in den Platz des Moduls** (`<modul>.settings`), nicht auf eine eigene Seite.
   Dann stehen sie unter dem Schalter, den sie betreffen.
5. **`summary` in `extension.json`** in Worten des Kunden. Der Schalter zeigt sie als Tooltip.
6. **Eigene Seiten** liegen in `extensions/<name>/routes/` und erscheinen unter dem Modul
   (`/crm/nocodb/…`). `extension.ts` nennt sie in `pages: ['/crm/nocodb']`; solange die
   Erweiterung aus ist, zeigt die Hülle dort „ausgeschaltet“. Einträge in der Seitenleiste des
   Moduls meldet sie mit `sideGroups: { <modul>: () => [...] }` an; das Layout des Moduls hängt
   `modules.sideGroups('<modul>')` an seine Gruppen.
7. **Braucht sie ein weiteres Modul**, steht es in `depends_on` ihrer `extension.json`
   (`kundenportal.projekte` braucht `projekte`), nicht im Modul. Fehlt es, wird sie nicht
   geladen; ist es aus, ruht sie, und ihr Schalter sagt „braucht Projekte“. Sie darf dann
   `public/` dieses Moduls importieren. Ebenso nennt sie eine **Core-Erweiterung**, die sie
   braucht (`automationen.n8n` braucht `core.webhooks`): ist die aus, ruht sie, und die
   Core-Erweiterung lässt sich erst ausschalten, wenn nichts Eingeschaltetes sie mehr nennt.
   Importiert wird aus ihr nie — was ein Modul von ihr braucht, bleibt im Core (`events.subscribe`).
8. **Ein Test „aus heißt aus“:** abschalten, dann liefert die API 404, und Zeitplan, Abonnement
   und Signal tun nichts (außer Aufräumen mit `cleanup=True`) (Beispiele: `test_api.py` der Zitat-Erweiterung, `test_n8n.py`,
   `test_schedules.py`).
9. **Nur für die Demo** (`"demo_only": true` in `extension.json`): etwa Beispiel-Widgets mit
   erfundenen Zahlen (`dashboard.beispiele`). Ohne `MODULSTACK_DEMO=1` ist sie aus, fehlt in
   `<ModuleExtensions>`, im Store und unter Über und lässt sich nicht einschalten — auch ein
   Eintrag in `modules.json` ändert daran nichts (`state.is_enabled`). Auf einer Demo ist sie
   wie jede andere von selbst an und schaltbar.
10. **Vorab für Business** (`"preview": true` in `extension.json`): eine neue Funktion, die Business-Kunden schon
    nutzen, bevor sie fertig ist. Ohne Business-Edition gibt es sie nicht; mit ist sie aus, bis ein Administrator
    sie im Modul einschaltet (Abzeichen „Vorab“). Ist sie fertig, fällt die Markierung weg – dann bekommt sie
    auch Community ([Editionen](../roadmap/v1-3/editionen.md#vorab-funktionen-entschieden-und-gebaut-7112026)).

## Ein Modul bauen

- **Tabellen umziehen, ohne Daten zu bewegen:** Modell in die Erweiterung mit festem `db_table`
  (dem alten Namen), im Modul `SeparateDatabaseAndState(state_operations=[DeleteModel], database_operations=[])`,
  in der Erweiterung dasselbe mit `CreateModel`, abhängig von der Migration des Moduls. Vorbild:
  `projekte.tickets` (`projekte.0004`, `projekte_tickets.0001`). Vor dem Commit gegen PostgreSQL und
  SQLite mit einer bestehenden Zeile prüfen.
- **Was andere Module über `public/` nutzen,** bleibt dort und geht über einen Anbieter, den die
  Erweiterung anmeldet (`register_ticket_links`); ist sie aus, liefert er leer.

- **Formulare mit Feldern von Erweiterungen:** Platz mit `props={{ values }}`; die Erweiterung
  schreibt in `values`, das Modul schickt es mit, und am Server meldet es das Ergebnis per Signal
  (Beispiel: `kundenportal.portal.newRequest` und `customer_ticket_created`).
- **`settingsHref`** in `module.ts`, sobald das Modul eine Einstellungsseite hat. Dort
  `<ModuleExtensions module="<modul>" />` vor den Beiträgen der Erweiterungen.
- **Plätze anbieten statt Funktionen fest einbauen.** Wo eine Erweiterung etwas beitragen
  könnte, etwa Knöpfe an einem Datensatz, Spalten oder Einstellungen, bekommt das Modul einen
  Platz (`<Contributions>`, `listFields`, Anbieter in `public/`).
- **Der Core kennt kein Modul**, das Modul kennt keine Erweiterung. Was eine Erweiterung vom
  Modul braucht, steht in dessen `public/`.

## Was noch fehlt

- **Erweiterungen, die ihr Modul mitbringt, aber das Produkt nicht will:** `product.json` kann
  Erweiterungen nennen, aber keine von vornherein abschalten. Bis dahin schaltet der
  Administrator sie nach der Installation ab.
- Nichts mehr im Core: eigene Seiten, `depends_on`, Signale (`connect_receiver`) und Einträge in
  der Seitenleiste (`sideGroups`) gibt es seit dem 21.10.2026.

## Was in den Modulen noch Erweiterung wird

Geprüft am 21.10.2026, eingetragen in die Roadmap des jeweiligen Moduls:

| Modul | Erweiterung | Stand |
|---|---|---|
| Dashboard | `dashboard.beispiele`, `dashboard.system` | ✅ herausgelöst |
| CRM | `crm.nocodb` ✅, `crm.anrufe` ✅, `crm.handy` ✅ | [CRM 0.7](../module/crm/roadmap/v0-7/index.md#funktionen-als-erweiterungen) |
| Tickets | `tickets.nocodb` (neu) | [Ticket 0.4](../module/tickets/roadmap/v0-4/index.md#als-erweiterung) |
| Projekte | `projekte.tickets` ✅ | [Projekte 0.4](../module/projekte/roadmap/v0-4/index.md) |
| Kampagnen | `kampagnen.umami` ✅, je Werbeplattform eine | [Kampagnen 0.2](../module/kampagnen/roadmap/v0-2/index.md#funktionen-als-erweiterungen) |
| Webseiten | `webseiten.umami`, `webseiten.vorlagen` | [Webseiten 0.4](../module/webseiten/roadmap/v0-4/index.md#funktionen-als-erweiterungen) |
| Skript | `scripts.whisper` ✅, `scripts.word` ✅, `scripts.video` ✅, `scripts.coach` ✅ | [Skript 1.0](../module/skript/roadmap/v1-0/index.md) |
| Kunden-Portal | `kundenportal.projekte` ✅, `kundenportal.rechnungen` | [Kunden-Portal 0.4](../module/kunden-portal/roadmap/v0-4/index.md#funktionen-als-erweiterungen) |
| Server | `libreworkspace.m23`, `libreworkspace.umstieg` | [Libre Workspace 0.10](../module/libreworkspace/roadmap/v0-10/index.md#funktionen-als-erweiterungen) |
| Desktop | `desktop.support` ✅ | [Desktop 0.3](../module/desktop/roadmap/v0-3/index.md) |
| Buchhaltung | `buchhaltung.erpnext` (beim Umbenennen von `erpnext`) | [Buchhaltung](../module/erpnext/index.md) |

Nichts herauszulösen im bestehenden Code: Tickets (Anbindungen sind schon Erweiterungen, NocoDB kommt gleich als eine), Automationen, Doku, Store.
