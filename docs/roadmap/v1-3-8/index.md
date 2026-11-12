# 1.3.8: Was die Module für 1.0 brauchen

**Status:** 🚧 in Arbeit — Teilen mit Gruppen, Suche über alle Module, Meldungen, Hilfe-Verweis und die Prüfung der Sprachen sind fertig (28.10.2026, für [Skript 0.12](../../module/skript/roadmap/v0-12/index.md)), ebenso der zweite Faktor (28.10.2026, für [Kunden-Portal 0.5](../../module/kunden-portal/roadmap/v0-5/index.md)) und Import und Export einer Liste (28.10.2026, für [CRM 0.8](../../module/crm/roadmap/v0-8/index.md)). Geplant am 28.10.2026 mit dem [Weg zu 1.0](../../module/weg-zu-1-0.md) der
Module: Viele Apps wirken heute wie Beta — sie gibt es, aber im Alltag fehlt ihnen, was ein
fertiges Werkzeug kann. Ein Teil davon ist in jedem Modul gleich (Import, Verlauf, Suche,
Prüfungen). Das baut der Core einmal, statt dass jedes Modul es selbst baut.

Der Core kennt dabei kein Modul: Jeder Baustein ist eine Stelle, an der sich ein Modul anmeldet
(`ready()`, `register()`), oder eine Prüfung, die über alle angemeldeten Module läuft.

## Punkte

| Punkt | Für | Aufwand | Status |
|---|---|---|---|
| [Reife-Prüfung je Modul](#reife-prüfung-je-modul) | alle | ½ Tag | ✅ |
| [Reife-Prüfung: Platzhalter mit Anführungszeichen](#reife-prüfung-platzhalter-mit-anführungszeichen) | alle | Stunden | ✅ |
| [Sprachen vollständig prüfen](#sprachen-vollständig-prüfen) | alle | ½ Tag | ✅ |
| [Barrierefreiheit prüfen](#barrierefreiheit-prüfen) | alle | 1½ Tage | ✅ |
| [Leistung mit großen Daten](#leistung-mit-großen-daten) | alle, [Demo](../../module/demo/roadmap/v1-0/index.md) | 1 Tag | ✅ |
| [Verknüpfte Spalten in `/api/db` in einer Abfrage](#verknüpfte-spalten-in-apidb-in-einer-abfrage) | [CRM](../../module/crm/roadmap/v1-0/index.md), [Ticket](../../module/tickets/roadmap/v1-0/index.md), [Projekt](../../module/projekte/roadmap/v1-0/index.md) | Stunden | ✅ |
| [Import aus CSV und Excel](#import-aus-csv-und-excel), Export der Liste | [CRM](../../module/crm/roadmap/v1-0/index.md), [Ticket](../../module/tickets/roadmap/v1-0/index.md), [Projekt](../../module/projekte/roadmap/v1-0/index.md), [Leistungen](../../module/leistungen/roadmap/v1-0/index.md) | 3 Tage | ✅ |
| [Verlauf und Papierkorb je Datensatz](#verlauf-und-papierkorb-je-datensatz) | CRM, Ticket, Projekt, [Automationen](../../module/automationen/roadmap/v1-0/index.md) | 3 Tage | ✅ |
| [Suche über alle Module](#suche-über-alle-module) | CRM, Ticket, Projekt, Leistungen, [Skript](../../module/skript/roadmap/v1-0/index.md) | 2 Tage | ✅ |
| [Teilen mit Gruppen](#teilen-mit-gruppen) | Skript, [KPI](../../module/kpi/roadmap/v1-0/index.md), [Dashboard](../../module/dashboard/roadmap/v1-0/index.md) | 1½ Tage | ✅ |
| [Meldungen an Konten](#meldungen-an-konten) | Skript (Erinnerung), später alle | ½ Tag | ✅ |
| [Zweiter Faktor für Portal-Konten](#zweiter-faktor-für-portal-konten) | [Kunden-Portal](../../module/kunden-portal/roadmap/v1-0/index.md) | 1½ Tage | ✅ |
| [Dienstkonten](#dienstkonten) | Automationen | 1 Tag | ✅ |
| [Aufbewahrungsfristen](#aufbewahrungsfristen) | [KI](../../module/ki/roadmap/v1-0/index.md), Ticket, Automationen | 1 Tag | ✅ |
| [Hilfe-Verweis je Modul](#hilfe-verweis-je-modul) | [Doku](../../module/doku/roadmap/v1-0/index.md), alle | ½ Tag | ✅ |
| [Onboarding je Modul](onboarding.md): Checkliste nach Rechten, Üben ohne Speichern, Lektionen aus Learn, neu starten in den Einstellungen | alle, [Learn](../../module/learn/roadmap/index.md) | 5 Tage | 🚧 Gerüst, Übungsmodus, CRM ✅ |
| [Seiten, die nie eingebettet werden](#seiten-die-nie-eingebettet-werden) | [Kunden-Portal](../../module/kunden-portal/roadmap/v1-0/index.md) (aus [1.3.5](../v1-3-5/index.md#sicherheits-review-vom-27102026)) | 1 Tag | ✅ |
| [Nummern eigener Tabellen je Unternehmen](#nummern-eigener-tabellen-je-unternehmen) | eigene Tabellen (aus [1.3.5, Stufe 6](../v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen)) | ½ Tag | ✅ |
| [Große Dateien hochladen](#große-dateien-hochladen) | [CRM 0.7, Gespräche](../../module/crm/roadmap/v0-7/gespraeche.md), [Kunden-Portal 1.0](../../module/kunden-portal/roadmap/v1-0/index.md) | ½ Tag | ✅ |
| [Anhänge als Baustein](#anhänge-als-baustein) | [Mail](../../module/mail/roadmap/v0-2/index.md), Ticket, Kunden-Portal, Gespräche | ½ Tag | ✅ |
| [Fenster ersetzen und abgreifen](#fenster-ersetzen-und-abgreifen) | [Desktop 0.4](../../module/desktop/roadmap/v0-4/index.md) | Stunden | ✅ |
| [Seiten von Erweiterungen an einem Datensatz](#seiten-von-erweiterungen-an-einem-datensatz) | [Skript 0.13](../../module/skript/roadmap/v0-13/index.md) (`scripts.video`) | Stunden | ✅ |
| [Erweiterungen anderer Module im Portal](#erweiterungen-anderer-module-im-portal) | [Ticket 0.7](../../module/tickets/roadmap/v0-7/index.md) (`tickets.zufriedenheit`) | Stunden | ✅ |
| [Sicherheits-Review vom 28.10.2026](#sicherheits-review-vom-28102026) | Kunden-Portal, Desktop, Skript, CRM | 1 Tag | ✅ |
| [Prüfen auf PostgreSQL und gegen einen Mailserver](#prüfen-auf-postgresql-und-gegen-einen-mailserver) | [Skript](../../module/skript/roadmap/v1-0/index.md), [Ticket](../../module/tickets/roadmap/v1-0/index.md), alle | 1 Tag | ✅ |
| [Sicherheits-Review vom 30.10.2026](#sicherheits-review-vom-30102026) | [KPI](../../module/kpi/roadmap/v1-0/index.md), [Ticket](../../module/tickets/roadmap/v1-0/index.md), [Kampagnen](../../module/kampagnen/index.md) | Stunden | ✅ |
| [Suche nur aus der Sitzung](#suche-über-alle-module) | [Mail 0.2](../../module/mail/roadmap/v0-2/index.md) | Stunden | ✅ |
| [Leserecht auf jedem Weg zu den Zeilen](#leserecht-auf-jedem-weg-zu-den-zeilen) | Suche, MCP, alle Module mit Leserechten | Stunden | ✅ |
| [Gemeinsame Bremsen, Ziel einer Verbindung](#sicherheits-review-vom-30102026) | [KI 1.0](../../module/ki/roadmap/v1-0/index.md), [Mail 0.2](../../module/mail/roadmap/v0-2/index.md), [Kunden-Portal 1.0](../../module/kunden-portal/roadmap/v1-0/index.md) | ½ Tag | ✅ |
| [Erweiterungen nur in der Demo](#erweiterungen-nur-in-der-demo) | [Dashboard 1.0](../../module/dashboard/roadmap/v1-0/index.md#noch-offen) (`dashboard.beispiele`) | Stunden | ✅ |
| [Filter aus einem Link, Karten nach der Richtlinie](#filter-aus-einem-link-karten-nach-der-richtlinie) | [Ticket 1.0](../../module/tickets/roadmap/v1-0/index.md#alle-tickets-einer-organisation), [CRM 0.9](../../module/crm/roadmap/v0-9/index.md#karten-an-der-organisation) | Stunden | ✅ |
| [Aufräumen, auch wenn eine Erweiterung aus ist](#aufräumen-auch-wenn-eine-erweiterung-aus-ist) | [Projekt](../../module/projekte/roadmap/v1-0/index.md) (`projekte.bausteine`), [CRM](../../module/crm/roadmap/v1-0/index.md) (`crm.gespraeche`) | Stunden | ✅ |
| [Nummern lesbar zeigen](#nummern-lesbar-zeigen) | [CRM](../../module/crm/roadmap/v0-7/nummern.md), [Ticket](../../module/tickets/index.md), [Projekt](../../module/projekte/index.md), [Leistungen](../../module/leistungen/index.md), [Kunden-Portal](../../module/kunden-portal/index.md) | Stunden | ✅ |
| [Menü je Eintrag der Seitenleiste](#menü-je-eintrag-der-seitenleiste) | [Projekt](../../module/projekte/roadmap/v1-0/bausteine.md#seitenleiste-der-bereiche) (`projekte.bausteine`), später [Skript](../../module/skript/roadmap/v1-0/index.md) | Stunden | ✅ |
| [Kontrast der Knöpfe beim Darüberfahren](#kontrast-der-knöpfe-beim-darüberfahren) | alle (aus [Kunden-Portal, Bausteine](../../module/projekte/roadmap/v1-0/bausteine.md)) | Stunden | ✅ |
| [Dienste mit langer Laufzeit, Python-Pakete der Module](#dienste-mit-langer-laufzeit-python-pakete-der-module) | [Mail 0.2](../../module/mail/roadmap/v0-2/index.md#neue-post-sofort-idle) (IMAP `IDLE`, `nh3`) | 1 Tag | ✅ |

**Fertig, wenn** jedes Modul seine 1.0 ohne eigenen Import, eigenen Verlauf, eigene Suche oder
eigene Prüfungen erreichen kann.

## Reife-Prüfung je Modul

**Heute:** Ob ein Modul die [Kriterien für 1.0](../../module/weg-zu-1-0.md#kriterien-für-10)
erfüllt, steht nur in der Doku. **Umsetzung:** `npm run reife -- <modul>` listet, was sich
messen lässt: `stage`, Tests je Endpunkt (Router ohne Test), englische Schlüssel, Einträge im
Sicherheitsvertrag, Test „aus heißt aus“ je Erweiterung, Sicherungsbeitrag, Nutzer-Hilfe.
**Dateien:** `core/tools/reife.mjs`. **Fertig, wenn** die Prüfung für jedes Modul eine Liste
mit ✅/○ zeigt und `module.json` mit `"stage": "release"` nur durchgeht, wenn alles ✅ ist.

✅ **Erledigt:** 29.10.2026 — `npm run reife -- <modul>|--alle [--markdown] [--json]`
(`core/tools/reife.mjs` mit `reife.test.ts`, `manage.py reife_daten` gibt aus, was sich in der Registry
angemeldet hat). Ampel je Kriterium; ein Modul, das sich ohne `stage` als Release ausgibt, aber nicht bereit
ist, ist rot und lässt die Prüfung mit Fehlercode 1 enden. Stand aller Module:
[Weg zu 1.0](../../module/weg-zu-1-0.md#stand-der-reife-prüfung) (29.10.2026: keines bereit, am nächsten
Desktop und Skript mit je 2 gelben Punkten; rot nur `stage` bei sechs Modulen ohne Angabe und Tests bei
Doku sowie Endpunkte mit Test bei Zugänge).

## Reife-Prüfung: Platzhalter mit Anführungszeichen

**Heute:** `endpointPattern` in `core/tools/reife.mjs` setzt für `{id}` nur Zeichen ohne `/`, Anführungszeichen
und Leerraum ein. Ein Test, der die Adresse als `f"…/{vorlage['id']}/…"` schreibt, zählt deshalb nicht als
Test des Endpunkts; die Tests mussten die Kennung erst in eine Variable legen (gefunden 30.10.2026 beim
Abarbeiten der Reife-Tabelle). **Umsetzung:** Platzhalter in `{…}` eines f-Strings bzw. `${…}` als Ganzes
erkennen, mit Fall in `reife.test.ts`. **Fertig, wenn** beide Schreibweisen als getestet zählen.

Erledigt (7.11.2026): `endpointPattern` nimmt `{…}` und `${…}` als Ganzes; Fälle mit `vorlage['id']` und
`row["id"]` in `reife.test.ts`.

## Sprachen vollständig prüfen

**Heute:** `translate.test.ts` prüft Platzhalter; fehlt ein englischer Text, steht still der
deutsche da ([Sprachen](../../frontend/sprachen.md)). **Umsetzung:** in `npm run check` je Modul
(und Erweiterung) gleiche Schlüssel in `de` und `en`, dazu eine Suche nach festen deutschen
Texten im Markup (Umlaute, Großbuchstabe + Leerzeichen außerhalb von `t()`), mit Liste der
Ausnahmen je Datei. **Fertig, wenn** ein fehlender englischer Text den Check rot macht.

✅ **Erledigt:** [`core/tools/check-i18n.mjs`](../../../core/tools/check-i18n.mjs) läuft am Ende von
`npm run check`: gleiche Schlüssel in `de` und `en` jeder `messages.ts` (Core, Module,
Erweiterungen) und feste deutsche Texte in Textknoten und Attributen für Menschen (`title`,
`placeholder`, `aria-label`, `alt`, `label`) der `.svelte`-Dateien. Ausnahmen mit Grund in
`core/tools/i18n-exceptions.json` (heute keine); `--list` zeigt alle Funde. Texte in `<script>`
erkennt die Prüfung nicht — die bleiben Sache des Reviews.

## Barrierefreiheit prüfen

**Heute:** Bausteine in `ui/` sind meist zugänglich, geprüft wird es nicht. **Umsetzung:**
axe-core in Browser-Tests der wichtigsten Seiten jedes Moduls (Liste, Detail, Formular, Dialog);
Grundregeln in der [Designrichtlinie](../../frontend/designrichtlinie.md): Labels, Fokus, Kontrast,
Status nicht nur als Farbe (der Punkt mit Tooltip braucht einen Text für Bildschirmleser).
**Fertig, wenn** ein Modul seine Seiten in einer Liste anmeldet und der Test ohne schwere Funde
durchläuft.

**Stand 29.10.2026:** `npm run a11y -- <adresse>` (`core/tools/a11y.mjs`, `a11y-pages.json`, `a11y_pages`
in `module.json`) prüft 30 Seiten hell und dunkel bei 390 und 1280 px. Behoben: Kontrast über Tokens
(`--muted-foreground`, `--destructive`, `--success`), Marke und Portalfarbe abgedunkelt, bis Weiß darauf
AA erreicht (`readableBrand`, `readableOnWhite`), Status-Punkte und Symbole mit `role="img"`, `<main>` in
der Hülle, eine benannte Navigation je Seitenleiste, Namen für Schieberegler, Fortschritt, Datei-Import,
Suchknopf, Modul-Links und die Motoren in den Skript-Einstellungen, fokussierbare ScrollArea — schwere
Funde 965 → 156 → 4, leichte 2 992 → 14. Bildschirmfotos hell/dunkel bei 390 und 1280 px ohne sichtbare
Verschlechterung. Regeln und Rest: [Barrierefreiheit](../../frontend/barrierefreiheit.md).

✅ **Erledigt:** 29.10.2026 — die 4 schweren Funde an der Ticketseite (`dl` um „Angelegt/Geändert“ ist
ein `div`) und die Reihenfolge der Überschriften (Kartentitel der Widgets und der CRM-Detailseiten als
`h2`, gleich aussehend) behoben. Lauf über 32 Seiten (128 Prüfungen): critical 0, serious 0, moderate 0,
minor 0. Von Hand bleiben Tastatur, Fokus nach Dialogen und das Vorlesen von Meldungen.

✅ **Erledigt (Portal):** 29.10.2026, für [Kunden-Portal 0.6](../../module/kunden-portal/roadmap/v0-6/index.md) —
ist das Konto ein Portal-Zugang, prüft `npm run a11y` die `a11y_portal_pages` seines Moduls
(`{portal_ticket}` = erstes Anliegen); vor jeder Prüfung geht die Maus aus dem Bild, sonst prüfte axe
die Hover-Farbe eines Knopfs. Die rote Marke (`Badge` `destructive`) nimmt `destructive-subtle` – vorher
4,1:1. Portal: 10 Seiten, keine schweren Funde.

## Leistung mit großen Daten

**Heute:** Demo-Daten sind klein ([1.3.7](../v1-3-7/index.md)). **Umsetzung:**
`DemoContext` mit Faktor (`--scale 100`); ein Leistungstest misst Listen, Filter und Suche
gegen Grenzen, die das Modul angibt (`register_demo_data(..., scale=True)`). **Fertig, wenn**
CRM mit 50 000 Organisationen und Ticket mit 100 000 Tickets im Test unter ihren Grenzen bleiben.

✅ **Erledigt:** 29.10.2026 — `npm run leistung -- --scale 1000` (Wegwerf-Datenbank,
`register_load_check`, `DemoContext.scale`, Masse in CRM, Tickets, Projekte; Export mit
`select_related` und Test). Lauf mit 50 000 Organisationen, 100 000 Tickets, 20 000 Projekten: alle
Zeiten unter den Grenzen, Listen unter 300 ms, Export von 100 000 Tickets gefiltert in 2,3 s. Über der
Grenze lag nur die Zahl der Abfragen in den Listen mit verknüpften Spalten — behoben im Punkt
[Verknüpfte Spalten in `/api/db` in einer Abfrage](#verknüpfte-spalten-in-apidb-in-einer-abfrage).
Technik und Zahlen: [Leistung mit großen Daten](../../backend/leistung.md).

✅ **Erledigt (aus Sicht eines Kontos):** 29.10.2026, für [Kunden-Portal 0.6](../../module/kunden-portal/roadmap/v0-6/index.md) —
`register_load_check(..., user=lambda context: …)`: der Punkt fragt in einer eigenen Sitzung als dieses
Konto (etwa ein Portal-Zugang), `None` lässt ihn aus. Test in `test_load_test.py`.

## Verknüpfte Spalten in `/api/db` in einer Abfrage

Aus dem [Leistungstest](#leistung-mit-großen-daten) vom 29.10.2026. **Heute:** `/api/db` liest
verknüpfte Spalten (`Table.column_source`, etwa die Organisation am Kontakt oder am Ticket) beim Ausgeben
je Zeile nach — 500 Kontakte brauchen 510 Abfragen, 50 Tickets oder Projekte 60. **Umsetzung:**
`base_queryset` in `database/db_api.py` nimmt `select_related(*related_paths(table))` wie der Export
(`platform/list_export.py`). **Fertig, wenn** die Listen von CRM, Ticket und Projekt im Leistungstest auch
bei der Zahl der Abfragen unter ihren Grenzen bleiben.

✅ **Erledigt:** 29.10.2026 — `list_rows` in `database/db_api.py` holt die Fremdschlüssel hinter
`column_source` mit `select_related(*related_paths(table))` (die Funktion liegt jetzt in
`database/tables.py`), die übrigen Wege (Anlegen, Ändern) über `prefetch_related_objects` in `out()`. Es
sind dieselben Werte wie vorher am einzelnen Objekt — nur in einer Abfrage. Tests je Modul zeigen gleich
viele Abfragen für 3 und 30 Zeilen und dieselben Werte wie je Zeile (Papierkorb, Unternehmen,
Spalten-Rechte). Leistungstest mit Faktor 1000: Kontakte-Liste 510 → 9 Abfragen, Ticket-Listen 60/61 →
10/11, Projekt-Listen 60/61 → 10/11.

## Import aus CSV und Excel

**Heute:** Übernahme gibt es nur als Abgleich (NocoDB, Frappe) oder als Sicherung des Kontos.
Wer von einem anderen Werkzeug kommt, hat eine Tabelle. **Umsetzung:** ein Import-Dialog im Core:
Datei, Spalten den Feldern zuordnen (mit Vorschlag), Vorschau, Fehler je Zeile, Dubletten nach
einem Schlüssel des Moduls (melden, überspringen, zusammenführen). Das Modul meldet an, welche
Tabelle mit welchen Feldern importierbar ist (`register_import`); geschrieben wird über dieselben
Prüfungen wie die API (Rechte, `DataRuleError`, Zusatzfelder aus [1.3.4](../v1-3-4/index.md)) —
[jeder Weg prüft gleich](../../konzept/sicherheit.md). Dazu der Rückweg: Export der
gefilterten Liste als CSV und Excel aus der [Datentabelle](../../frontend/datentabelle.md)
(ausgeblendet ohne Recht `core.export`). **Fertig, wenn** das CRM 5 000
Organisationen aus einer Excel-Datei übernimmt, mit Bericht und ohne Dubletten.

✅ **Erledigt** (28.10.2026, für [CRM 0.8](../../module/crm/roadmap/v0-8/index.md)): `register_import(ImportTarget)`
in der Registry — Felder mit Aliasen für den Vorschlag, `prepare`/`find`/`write` des Moduls, auf Wunsch
`session` für ein Verzeichnis je Lauf. [`platform/tabular.py`](../../../core/backend/platform/tabular.py)
liest CSV (UTF-8 oder Windows-1252, `;`/`,`/Tab), xlsx (erstes Blatt, ohne XML-Parser, Grenzen beim
Entpacken) und vCard und schreibt CSV und xlsx (Formeln aus Daten werden Text) — ohne neue
Abhängigkeit. [`platform/imports.py`](../../../core/backend/platform/imports.py): `GET /api/imports`,
`POST /api/imports/<name>/analyze` und `…/run` (Zuordnung, `skip`/`update`/`create`, `dry_run` in einer
Transaktion, die zurückrollt; Savepoint je Zeile; Zusatzfelder geprüft wie die API, beim Ergänzen nur
leere); höchstens 5 MB und 10 000 Zeilen, Bremse 30 Läufe und 300 Proben je Stunde, Modul an und
Schreibrecht der Tabelle, Demo-Konten dürfen (`demo_gate.WRITABLE`), jeder Lauf im Ereignisspeicher
(`core.import`). Die Datei wird nie gespeichert. Oberfläche: `design/import/ImportWizard.svelte`.
Export: [`platform/list_export.py`](../../../core/backend/platform/list_export.py), `GET /api/export/<tabelle>`
mit der Abfrage der Liste (Filter, Suche, Sortierung wie `/api/db`), `columns` und `labels`, höchstens
50 000 Zeilen, `require_export` und `log_export`; in der Datentabelle `exportTable` (Knopf
„Exportieren“ nur mit dem Recht). Tests: `platform/test_imports.py`, `api/imports.test.ts`. Mit den
Entwicklungsdaten geprüft; ein Leistungstest mit 5 000 Zeilen steht mit [Leistung mit großen
Daten](#leistung-mit-großen-daten) aus.

## Verlauf und Papierkorb je Datensatz

**Heute:** Der Ereignisspeicher weiß, *dass* etwas geschah; *was* sich an einem Datensatz
geändert hat und wer es war, sieht niemand, und Gelöschtes ist weg. **Umsetzung:** Änderungen
je Feld (alt → neu, wer, wann) für Tabellen, die das Modul anmeldet; Baustein „Verlauf“ für die
Detailseite; Löschen legt in den Papierkorb (30 Tage, einstellbar), Wiederherstellen mit Recht.
Die Sicherung nimmt den Papierkorb mit. **Fertig, wenn** am CRM-Kontakt sichtbar ist, wer die
Telefonnummer geändert hat, und ein gelöschtes Ticket zurückkommt.

✅ **Erledigt:** 29.10.2026 — `Table(history=True, trash=True)`, erfasst am Modell über jeden
Weg (Oberfläche, API, MCP, Import, Massenänderung, `QuerySet.update`, Automation, Sicherung) mit
dem Weg je Eintrag; lesen nur mit Recht auf Zeile, Spalte und Unternehmen (`/api/history`);
Löschen legt in den Papierkorb und blendet überall aus (`objects`), Kaskaden und Signale anderer
Module erst beim endgültigen Löschen; wiederherstellen mit Schreibrecht, endgültig und Fristen nur
Administratoren (leeren und Fristen mit frischer Anmeldung); Nummern bleiben vergeben, Abgleiche
holen Gelöschtes nicht neu herein, Zusammenführen und Demo löschen endgültig, das Einspielen einer
Sicherung holt ihre Zeilen aus dem Papierkorb; anders als geplant nimmt die Sicherung als Datei
Gelöschtes bewusst nicht mit (es käme beim Einspielen lebend zurück), die Server-Sicherung der
Datenbank enthält es. Eingeschaltet für CRM-Organisationen und -Kontakte
und Tickets; Projekte folgen mit ihrer [1.0](../../module/projekte/roadmap/v1-0/index.md). Baustein
„Änderungen“ an Organisation, Kontakt und Ticket, Einstellungen → Daten → Papierkorb. Ein Kunde im
Portal sieht nichts von einer Organisation im Papierkorb (Review 29.10.2026). Technik:
[Verlauf und Papierkorb](../../backend/verlauf-und-papierkorb.md).

## Suche über alle Module

**Heute:** Jedes Modul sucht in seiner Liste. **Umsetzung:** `register_search(module, search)`
— das Modul liefert Treffer (Titel, Art, Adresse) nur aus dem, was das Konto lesen darf; die
Kopfzeile sucht über alle (⌘K), sortiert nach Art. Bei PostgreSQL Volltext, bei SQLite `LIKE`.
**Fertig, wenn** eine Telefonnummer Kontakt, Ticket und Projekt des Kunden findet.

✅ **Erledigt (Baustein):** `register_search(module, search)` in der Registry, `GET /api/search?q=`
([`platform/search.py`](../../../core/backend/platform/search.py)): fragt die Anbieter
eingeschalteter Module, die das Konto sieht, höchstens 8 Treffer je Modul, nur Pfade der App; ein
scheiterndes Modul nimmt die anderen nicht mit. Im App-Menü der Kopfzeile stehen die Treffer unter
den Apps, ⌘K/Strg+K öffnet es. Bei beiden Datenbanken `icontains`. Erster Anbieter: Skript, seit
[CRM 0.8](../../module/crm/roadmap/v0-8/index.md) auch das CRM (Organisationen und Kontakte, auch über
die Telefonnummer). Offen: Ticket, Projekt melden ihre Suche an (deren 1.0).

✅ **Nur aus der Sitzung** (30.10.2026, für [Mail 0.2](../../module/mail/roadmap/v0-2/index.md)):
`register_search(module, search, session_only=True)` — ein Modul, dessen Router nur aus der Sitzung
erreichbar ist (`session_only`), liefert auch in `/api/search` mit einem API-Schlüssel nichts; sonst
wäre die Suche ein zweiter Weg daran vorbei. Test: `core/backend/platform/test_search.py`.
**Erledigt:** 30.10.2026.

## Leserecht auf jedem Weg zu den Zeilen

✅ Aus der Runde vom 30.10.2026 zu Suche und `base_queryset`: Das Leserecht einer Tabelle
(`Table.read_right`) galt bisher nur am Endpunkt `/api/db`; andere Wege zu denselben Zeilen (Suche
über alle Module, Werkzeuge und Endpunkte der Module) mussten es selbst prüfen. Jetzt prüft es
`base_queryset` wie schon `Table.access` — ohne Recht keine Zeile, auf jedem Weg gleich. Die Suche
über alle Module fragt Anbieter nur, wenn Modul **und** Erweiterung für das Konto frei sind
(`module_usable`, dieselbe Tür wie vor `/api/db`). Welche Helfer ein neuer Weg nimmt, steht unter
[Datenmodell](../../backend/datenmodell.md#andere-wege-zu-denselben-zeilen). Test:
`core/backend/database/test_read_right_paths.py`.

**Erledigt:** 30.10.2026.

## Teilen mit Gruppen

**Heute:** Einträge gehören einem Konto (`Owned`) oder allen. **Umsetzung:** ein Baustein „Teilen“
(Gruppe oder Konto, lesen oder bearbeiten) für `Owned`-Tabellen, geprüft in `/api/db` wie die
übrigen Rechte. **Fertig, wenn** ein Skript für die Gruppe Vertrieb freigegeben ist und ein
Konto außerhalb es nicht sieht.

✅ **Erledigt:** Modell `core.Share` (Tabelle, Zeile, Gruppe, `read`/`write`; Migration `0028`),
`Table(sharable=True)` für die Zeile, die geteilt wird, `Table(shared_with="<pfad>")` für das, was an
ihr hängt ([`database/sharing.py`](../../../core/backend/database/sharing.py)). `/api/db` sieht eigene
und freigegebene Zeilen, ändert mit `write`, löscht und teilt nur als Besitzer; teilbare Tabellen
tragen `share_level` und `owner_name`. Was ein Mitglied an einer fremden Zeile anlegt, gehört deren
Besitzer. Verweise auf geteilte Zeilen prüft `check_reference` (Inhalt nur auf bearbeitbaren
Inhalt). `GET/PUT /api/shares/<tabelle>/<id>` nur mit Sitzung, wählbar sind die eigenen Gruppen
(Admin: alle); im Frontend `ShareDialog.svelte`. Freigaben gehen mit der Zeile. Nur Gruppen, keine
einzelnen Konten — deren Liste sieht nur ein Administrator. Die Sicherung nimmt weiter nur eigene
Zeilen. Tests: `database/test_sharing.py`, im Modul `test_sharing.py`.

## Meldungen an Konten

Dazugekommen am 28.10.2026 für die Erinnerung von [Skript](../../module/skript/roadmap/v1-0/index.md):
Ein Modul meldet einem Konto etwas, ohne dass es gerade in der App ist.

✅ **Erledigt:** `core.Notification` (Migration `0029`) und
[`platform/notifications.py`](../../../core/backend/platform/notifications.py): `notify(user,
module=…, key=…, params=…, href=…, dedupe=…)` — der Text ist ein Schlüssel für `t()` des Moduls,
`href` nur ein Pfad der App, `dedupe` macht „einmal am Tag“; nur solange das Modul an ist und das
Konto es sieht; je Konto die neuesten 100. `GET /api/notifications`, `POST /api/notifications/read`
nur eigene, nur mit Sitzung. Die Glocke in der Kopfzeile (`NotificationBell.svelte`) fragt beim
Laden, alle fünf Minuten und wenn das Fenster nach vorn kommt. Offen: Meldung per Mail, und dass
ein Konto Meldungen je Modul abschaltet (heute schaltet das Modul selbst ab, wie Skript).

## Zweiter Faktor für Portal-Konten

**Heute:** Das Team meldet sich über Libre Workspace an, der zweite Faktor liegt dort
([Anmeldung](../../backend/anmeldung.md)). Portal-Konten melden sich lokal an — ohne zweiten
Faktor. **Umsetzung:** TOTP mit Wiederherstellungscodes für lokale Konten, Pflicht je
Unternehmen einstellbar, Zurücksetzen durch das Team nur mit frischer Anmeldung. **Fertig, wenn**
ein Portal-Konto mit TOTP angemeldet wird und der Sicherheitsvertrag die neuen Wege kennt.

✅ **Erledigt:** [`accounts/two_factor.py`](../../core/backend/accounts/two_factor.py) und
`/api/auth/2fa` (Migration `0030`): TOTP nach RFC 6238 aus der Standardbibliothek, Geheimnis
verschlüsselt ([`platform/sealed.py`](../../core/backend/platform/sealed.py), AES-GCM aus `SECRET_KEY`),
zehn Wiederherstellungscodes als SHA-256, kein Zeitschritt zweimal. Greift nach Passwort, Code per
Mail **und** Anmeldelink (die beweisen nur das Postfach) über eine offene Anmeldung in der Sitzung
(`POST /api/auth/2fa/verify`); `TwoFactorMiddleware` meldet jede Sitzung ohne bestandenen Faktor ab
(auch `/admin`). Pflicht je Unternehmen für Portal-Zugänge (`Company.portal_two_factor`), dann nur die
Einrichtung erreichbar; für Konten des Teams mit Passwort freiwillig (Mein Konto → Passwort).
Einrichten mit QR-Code im Browser (`uqr`, kein Dienst von außen), frisch angemeldet; abschalten frisch
und mit Code; Zurücksetzen durch das Team am Zugang (Kunden-Portal) oder `manage.py
zweiter_faktor_zuruecksetzen`. Demo-Konten richten keinen ein. Neue Wege im Sicherheitsvertrag; Tests:
`accounts/test_two_factor.py`. Einzelheiten: [Portal-Konten](../../backend/portal-konten.md#zweiter-faktor).

## Dienstkonten

**Heute:** n8n und Activepieces sprechen mit dem Schlüssel eines Administrators. **Umsetzung:**
Konten ohne Menschen, mit festen Rechten, nur mit API-Schlüssel, sichtbar unter Einstellungen →
Konten; heikle Wege bleiben ihnen verschlossen wie jedem API-Schlüssel. **Fertig, wenn** die
Automationen mit einem Dienstkonto laufen, das nur die Rechte seiner Vorlagen hat.

Gebaut (7.11.2026): `ServiceAccount` (Core) – unter Einstellungen → Organisation → Konten „Dienstkonto anlegen“
(Name `dienst-<name>`), Abzeichen „Dienstkonto“, Rechte und Gruppen wie jedes Konto, „Schlüssel“ (anlegen – das
Geheimnis nur einmal –, ansehen, widerrufen), „Abschalten“ (Konto aus, alle Schlüssel widerrufen). Nur ein
Administrator, frisch angemeldet, nur in der Sitzung (`/api/groups` in `SESSION_ONLY`); Schlüssel nur für
Dienstkonten, nie für Menschen. Ein Dienstkonto meldet sich nie im Browser an (Passwort, Link, Code, OIDC), hat
kein Passwort, ist nie Administrator, bekommt beim Anlegen „Daten exportieren“ (ohne gilt kein Schlüssel), sieht
alle Unternehmen und fehlt in jeder Auswahl von Menschen (`team_members`) und im Fortschritt im Team. Tests:
`test_service_accounts.py`.

Erledigt (7.11.2026): Die Automationen (n8n, Activepieces) stellen ihren Schlüssel für das Dienstkonto
„Automationen“ aus (`service_accounts.ensure`), nicht mehr für den Administrator, der einspielt. Es kommt in
die Gruppen der Module, die die Vorlage braucht (`needs`, `grant_module_access`); nur für Administratoren
freigegebene Module bleiben ihm zu. Schaltet man es ab, gelten die Schlüssel aller Programme nicht mehr. Schon
eingespielte Automationen behalten ihren alten Schlüssel, bis man sie aktualisiert oder neu einspielt.

## Aufbewahrungsfristen

**Heute:** Daten bleiben, bis jemand sie löscht. **Umsetzung:** ein Modul meldet Tabellen mit
Frist an (`register_retention`), ein Zeitplan löscht, was älter ist; die Frist ist in den
Einstellungen sichtbar. **Fertig, wenn** Unterhaltungen der KI und Läufe der Automationen nach
ihrer Frist verschwinden und das im Protokoll steht.

Erledigt (7.11.2026): `register_retention(name, model=, field=, days=, label=, module=)`; der Zeitplan
`core.retention` löscht täglich endgültig, was älter ist, und schreibt je Tabelle `core.retention.deleted` in den
Ereignisspeicher. Einstellungen → Daten → Aufbewahrung (Administrator, frisch angemeldet, nur Sitzung): Frist je
Tabelle, 0 = nie (`DATA_DIR/retention.json`). Angemeldet: Unterhaltungen der KI (180 Tage nach der letzten
Nachricht), fertige Läufe der eigenen Regeln (90 Tage). Tests: `test_retention.py`. Tickets haben noch keine
Frist – ihre Daten sind Geschäftsdaten; das entscheidet das Modul.

## Hilfe-Verweis je Modul

**Heute:** Die Doku kennt die Module, die Module verweisen nicht auf sie. **Umsetzung:** `help`
in `register()` (Seite der Nutzer-Hilfe je Adresse); „?“ in der Kopfzeile öffnet sie in der App
[Doku](../../module/doku/index.md). **Fertig, wenn** „?“ auf jeder Seite eines Moduls mit Hilfe
zu ihr führt.

✅ **Erledigt (Baustein):** `help` im Eintrag von `register()` — Pfad der App (ein Stern je
Abschnitt) zu einer Seite der Doku mit Anker, der längste Pfad gewinnt (`helpPageFor` in
`shell/registry.ts`). `HelpButton.svelte` in der Kopfzeile öffnet sie in der App mit `docsViewer`
(`/doku?seite=…`); ohne Eintrag oder ohne Doku-App fehlt das „?“. Erster Nutzer: Skript
([So geht’s](../../module/skript/hilfe.md)); die übrigen Module ziehen mit ihrer 1.0 nach.

✅ **Erledigt (Seite der App):** 29.10.2026, für [Kunden-Portal 0.6](../../module/kunden-portal/roadmap/v0-6/index.md) —
beginnt ein Eintrag in `help` mit `/`, ist er eine Seite der App: das „?“ führt direkt dorthin, auch ohne
Doku-App und auch im Portal (Kunden erreichen die Doku nicht); auf dieser Seite selbst fehlt es.

## Seiten, die nie eingebettet werden

**Heute:** Der Caddy des Containers lässt die Seiten des Kunden-Portals nicht in fremden Rahmen
laufen; `core/deploy/linux/Caddyfile.snippet` kann das im Betrieb auf Debian nicht, weil der Core
die Pfade eines Moduls nicht kennt (und Libre Workspace den Rest einbettet). Offen geblieben aus dem
[Sicherheits-Review vom 27.10.2026](../v1-3-5/index.md#sicherheits-review-vom-27102026).
**Umsetzung:** ein Modul meldet Pfade an, die nie eingebettet werden; der Installer schreibt daraus
die Regel. **Fertig, wenn** das Portal auf Debian in keinem fremden Rahmen öffnet.

✅ **Erledigt:** 30.10.2026. Ein Modul (oder eine Erweiterung) nennt die Pfade in `module.json`
(`extension.json`): `"never_embedded": ["/kundenportal"]`. `install.sh` ersetzt im Caddy-Block die
Zeile `@@NEVER_EMBEDDED@@` durch die Regel (`core/deploy/linux/never_embedded.py`): diese Seiten nur im
Rahmen der eigenen Adresse (`frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN`), der Rest bleibt
einbettbar für Libre Workspace. Ein Pfad gilt nur, wenn er dem Modul gehört (`/<modul>` oder darunter)
und aus Kleinbuchstaben, Ziffern, `-`, `_` besteht – was nicht passt, fällt mit einer Warnung weg; so
sperrt kein Modul die ganze App, und nichts aus `module.json` wird zu Text für Caddy. Die Regel entsteht
beim Einrichten (`install.sh`, auch erneut aufgerufen); `update.sh` ändert den Caddy-Block nicht.
Der Caddy des Containers (WebSuite) nennt dieselben Pfade, ein Test vergleicht beide. Tests:
`core/deploy/test_never_embedded.py` (mit `caddy adapt`), `products/websuite/tests/test_websuite_docker.py`.

## Nummern eigener Tabellen je Unternehmen

**Heute:** Eine eigene Tabelle „je Unternehmen“ zählt ihre Nummern über alle Unternehmen
(`counter` an der Tabelle, eindeutig je Tabelle und Nummer). **Umsetzung:** mit „Kurzzeichen vor
die Nummer“ (`Company.number_prefix`) ein Zähler je Tabelle und Unternehmen und das Kurzzeichen vor
der Kennung (`OM-FZ7`); `update_display_ids` lässt es stehen. **Fertig, wenn** die Nummern einer
Tabelle je Unternehmen nicht verraten, wie viele Zeilen ein anderes anlegt.

Erledigt (7.11.2026): `CustomTableCounter` (Tabelle, Unternehmen) – eine Tabelle „je Unternehmen“ zählt für ein
Unternehmen mit „Kurzzeichen vor die Nummer“ in eigenem Kreis (`OM-FZ7`), die übrigen gemeinsam weiter. Eindeutig
ist die Nummer jetzt je Tabelle und Unternehmen. `update_display_ids` lässt das Kurzzeichen stehen; das
Einspielen einer Sicherung setzt den Kreis des Unternehmens weiter. Tests: `test_companies_stufe6.py`.

## Große Dateien hochladen

Für die Aufnahmen der [Gespräche](../../module/crm/roadmap/v0-7/gespraeche.md) (bis 2 GB je Datei).
**Heute:** Django schreibt hochgeladene Dateien in den Zwischenspeicher des Systems (`/tmp`, im
Container oft klein), jedes Modul prüft die Grenze selbst an `Content-Length`, und WebDAV nach
Nextcloud steckt in drei Erweiterungen (`crm.nextcloud`, `crm.gespraeche`, `tickets.nextcloud_deck`).
**Umsetzung:** `FILE_UPLOAD_TEMP_DIR` unter `DATA_DIR` (dann ist das Ablegen ein Umbenennen auf
derselben Platte), ein Baustein `upload_limit(request, bytes)` für die Prüfung vor dem Lesen und ein
gemeinsamer WebDAV-Client im Core (`MKCOL`, `PUT` mit `If-None-Match`, `GET` mit `Range`).
**Fertig, wenn** eine Datei von 2 GB ohne vollen `/tmp` ankommt und die drei Erweiterungen denselben
Client nehmen.

✅ **Teilweise erledigt (28.10.2026): die Grenze vor dem Lesen.** Baustein
`core/backend/platform/uploads.py`: `upload_limit(bytes)` unter `@router.post` prüft die Länge der
Anfrage vor Anmeldung, CSRF und Formular und antwortet mit 413; `check_request_size` für Endpunkte,
die `request.FILES` selbst lesen. Alle Upload-Wege nehmen ihn (Profilbild, Logos, Aussehen,
Fehlermeldung, Sicherung, Module, Ticket- und Portal-Anhänge, Dokumente, Skript-Aufnahmen,
Gespräche); ein Vertragstest meldet jeden Endpunkt mit Dateien ohne Grenze. Caddy begrenzt den Rumpf
(`request_body`, 2100 MiB, im Container für `/api/portal/*` 210 MiB).

✅ **Erledigt (29.10.2026): Zwischenspeicher und WebDAV-Client.** `FILE_UPLOAD_TEMP_DIR` ist
`DATA_DIR/tmp/uploads` (nicht mehr `/tmp`); Reste nach abgebrochenen Uploads räumt die Aufgabe
`core.uploads.cleanup` nach einem Tag weg. Der WebDAV-Client steht einmal im Core,
`core/backend/outbound/webdav.py`, über den Weg nach außen (Zeitlimits, Protokoll, keine
Weiterleitungen, Demo-Sperre): `PROPFIND` mit Tiefe 0 und 1 (Antwort höchstens 4 MB, nur UTF-8, ohne
`DOCTYPE`/`ENTITY`, `xml.etree`), `GET` gestreamt mit Grenze und Gesamtfrist, `PUT` gestreamt mit
`If-None-Match: *` und Zähler statt Überschreiben, `MKCOL` je Stufe, `DELETE`, `MOVE`; Pfade und Namen
(`clean_path`, `clean_folder`, `clean_name`, `join`) aus den Erweiterungen in den Core gezogen.
`crm.nextcloud`, `crm.gespraeche` und `tickets.nextcloud_deck` nehmen ihn statt ihrer drei Kopien;
neu nutzt ihn `kundenportal.dokumente` für die Dokumente aus dem Kundenordner
([Kunden-Portal 1.0](../../module/kunden-portal/roadmap/v1-0/index.md)). Beschrieben unter
[Verbindungen → Dateien über WebDAV](../../backend/verbindungen.md#dateien-über-webdav); Tests
`core/backend/outbound/test_webdav.py`, `core/backend/platform/test_uploads.py`. Im Sicherheits-Review
gefunden und behoben: XML in UTF-16 umging die Prüfung auf `DOCTYPE` (Test dazu).

## Anhänge als Baustein

Gewünscht am 28.10.2026 mit [Mail 0.1](../../module/mail/roadmap/v0-1/index.md). **Heute:** Typ am
Inhalt erkennen (die ersten Bytes), sichere Endung, Ausliefern mit `nosniff` und
`Content-Security-Policy: sandbox`, im Betrieb über Caddy (`X-Accel-Redirect`) - das steht fast gleich
in `tickets/attachments.py`, `mail/files.py`, den Dokumenten des Kunden-Portals und den Gesprächen.
**Umsetzung:** `core/backend/platform/files.py` mit `detect(head)`, `safe_name(name)` und
`serve(file, name, content_type, download=…)`; die Module nehmen ihn und behalten nur, wer was sehen
darf. **Fertig, wenn** es die Erkennung und die Köpfe einmal gibt und ein Test des Core sie prüft.

Erledigt (7.11.2026): `core/backend/platform/files.py` mit `detect`, `safe_name`, `serve` (ein Typ, der nicht aus
`detect` kommt, wird immer Download); Tickets, Mail und Projekte nehmen ihn (Test: `test_files.py`). Die Gespräche
behalten ihre eigene Erkennung (Audio, Text, Word) – sie liefern schon mit denselben Köpfen aus.

## Fenster ersetzen und abgreifen

✅ Für [Desktop 0.4](../../module/desktop/roadmap/v0-4/index.md) (Fenster je Konto): der Core hält
die offenen Fenster (`core/frontend/shell/windowManager.svelte.ts`) nur im Speicher des Tabs; das
Konto speichert der Desktop. Dafür bekommt `windowManager` zwei Wege, ohne ein Modul zu kennen:
`replace(raw)` setzt gespeicherte Fenster ein (geprüft wie der Speicher des Tabs,
`restoreWindows`; `z` neu gezählt, doppelte Kennungen einmal) und `snapshot()` gibt eine schlichte
Kopie zum Speichern.

**Erledigt:** `WindowStack.replace` in `windows.ts` mit Tests in `windows.test.ts`.

## Seiten von Erweiterungen an einem Datensatz

✅ Für [Skript 0.13](../../module/skript/roadmap/v0-13/index.md): der Teleprompter von `scripts.video`
liegt unter `/scripts/<id>/video`, also an einem Skript statt unter einem festen Pfad. `pages` einer
Erweiterung kannte nur feste Anfänge (`/crm/nocodb`); jetzt steht `*` für einen Abschnitt der Adresse
(`/scripts/*/video`), wie schon bei `help`. Ist die Erweiterung aus, zeigt die Hülle dort „ausgeschaltet“.
Dazu im Teilen-Dialog (`ShareDialog.svelte`): beim Öffnen bekommt der Dialog selbst den Fokus, nicht das
ⓘ im Titel — dessen Tooltip ging sonst von selbst auf.

Aus der Barrierefreiheit der Skript-Seiten (axe und ein Durchgang nur mit der Tastatur, Skript 0.13)
dazu: der Teilen-Dialog gibt den Fokus beim Schließen an den Knopf zurück, der ihn öffnete; der App-Knopf
heißt „Apps – Skript üben“ statt mit dem Schlüssel des Moduls (`modules.active` übersetzt wie `all`); die
Zahl „Neuerungen“ im Fenster „Neu in …“ hat genug Kontrast (Info-Farbe statt Primär auf Primär/10).

**Erledigt:** `activeExtension` in `core/frontend/shell/registry.ts` mit Test in `registry.test.ts`
(29.10.2026).

## Erweiterungen anderer Module im Portal

✅ Für [Ticket 0.7](../../module/tickets/roadmap/v0-7/index.md): die Bewertung nach „erledigt“
(`tickets.zufriedenheit`) steht im Kunden-Portal am Anliegen, ist aber eine Erweiterung der Tickets.
Ein Portal-Konto erreichte bisher nur die Router und Seiten **seines** Moduls und dessen Erweiterungen
(`kundenportal`, `kundenportal.projekte`). Jetzt gehört auch eine Erweiterung eines anderen Moduls zum
Portal, wenn sie das Portal-Modul in `depends_on` nennt **und** die Berechtigung `portal` hat
(`platform.portal.serves_portal`) - für die Tür (`portal_gate.allowed_for_portal`, nur ihre Router mit
`portal=True`) und für die Liste der Hülle (`/api/modules/enabled`). Das Modul selbst (`tickets`) und seine
übrigen Erweiterungen bleiben für Portal-Konten zu.

**Erledigt:** `serves_portal` in `core/backend/platform/portal.py`, Test in
`modules/tickets/extensions/zufriedenheit/backend/test_zufriedenheit.py` (29.10.2026).

## Prüfen auf PostgreSQL und gegen einen Mailserver

✅ **Erledigt (29.10.2026):** `npm run test:postgres` (`core/tools/pg-test.sh`) startet einen
Wegwerf-Container `postgres:17` (nur `127.0.0.1`, freier Port) und prüft `migrate` von leer, das
Upgrade vom neuesten Tag `v*-beta.*` (im temporären `git worktree`, mit Demo-Daten) und den vollen
pytest-Lauf. `npm run test:mail` (`pytest --mailserver -m mailserver`) prüft Mail → Ticket → Antwort →
Mail gegen GreenMail mit IMAP und SMTP über TLS; ohne `--mailserver` werden diese Tests übersprungen.
Befehle: [Tests mit PostgreSQL und Mail](../../backend/entwicklung.md#tests-mit-postgresql-und-mail).

Gefunden und behoben: Die gemeinsame Zeile von `CompanySettings` und der gemeinsame Zähler der Projekte
haben `pk=1` von Hand — unter PostgreSQL bewegt das die Zählung der Kennungen nicht, die erste eigene
Zeile eines Unternehmens bekam auch die 1 und scheiterte (Fristen, Textbausteine, Kategorien, Entwürfe
der KI je Unternehmen; Nummernkreis der Projekte mit Kurzzeichen). Neu `advance_sequence` in
`core/backend/database/sequences.py`; Tests `modules/tickets/backend/test_eigene_zeile.py` und
`modules/projekte/backend/test_nummern.py` (scheitern auf PostgreSQL ohne den Fix).

## Sicherheits-Review vom 28.10.2026

✅ Sechste Runde (zweiter Faktor, Dokumente, Desktop, Teilen, Suche, Gespräche). Behoben im Core, je
mit Test:

- **Uploads:** Grenze vor dem Lesen an jedem Weg, Caddy begrenzt den Rumpf (siehe
  [Große Dateien hochladen](#große-dateien-hochladen)).
- **Zweiter Faktor:** ein Code gilt auch bei gleichzeitigen Anfragen nur einmal (bedingtes Update
  statt Zeilensperre). Setzt das Team ihn zurück (Einstellungen oder
  `manage.py zweiter_faktor_zuruecksetzen`), gelten auch Schlüssel und OAuth-Tokens des Kontos nicht
  mehr; nach dem Einrichten bietet die Seite an, ältere zu widerrufen (`POST /api/auth/2fa/revoke-access`,
  frisch angemeldet).
- **Pfade der App:** ein Helfer `platform/app_paths.py` für Meldungen, Suche und Desktop, wie
  `appPath()` im Browser; `windowManager.openPage` nimmt nur solche Pfade, eine Adresse der App selbst
  öffnet `openLink` als Seite.
- **Teilen:** eine Freigabe an eine Gruppe, die der Besitzer verlassen hat, bleibt stehen, wird aber
  nicht hochgestuft; Freigaben folgen dem Umbenennen einer Gruppe und gehen mit ihr.

**Erledigt:** 28.10.2026.

✅ Siebte Runde (Import und Export, mit [CRM 0.8](../../module/crm/roadmap/v0-8/index.md#sicherheits-review-vom-28102026)).
Behoben im Core, je mit Test (`platform/test_imports.py`, `database/test_companies.py`):

- **Lineare Zerlegung:** xlsx über `platform/xml_scan.py` (Start- und Endtags in einem Durchlauf,
  fehlende Endtags bleiben linear) — ein Baustein auch für andere Zerleger ohne XML-Parser; Tags in
  Texten aus Helpdesk, Frappe und Untertiteln ebenso.
- **Export und Import folgen dem Modul:** `/api/export/<tabelle>` und `/api/imports/<name>` stehen an
  der Modul-Tür, und die Endpunkte prüfen selbst (`module_gate.module_usable`).
- **Import:** Probe-Lauf prüft die ersten 1000 Zeilen und sagt es; Demo-Konten mit kleinerer Bremse
  und höchstens 200 Zeilen; Pflichtfelder und Prüfregeln gelten für jede Zeile, auch ohne
  zugeordnetes Zusatzfeld.
- **CSV:** ein zu langes Feld ist ein Satz, kein Fehler 500; der Export setzt jede Zelle in
  Anführungszeichen und schützt Formeln auch nach Leerzeichen.
- **Team eines Unternehmens:** `companies.team_members(…)`, `team_members_for(user)`,
  `is_team_member(…)` — Mitglieder, Gruppen, Administratoren, nie Portal-Konten. Für alles, was einem
  Menschen etwas zuteilt.

**Erledigt:** 28.10.2026.

✅ Achte Runde ([Mail 0.1](../../module/mail/roadmap/v0-1/index.md#sicherheits-review-vom-28102026)). Im Core:

- **Sitzung erkennen:** `access.via_session(request)` - kam die Anfrage über die Sitzung, nicht per
  Schlüssel? Für Wege, die nur ein Mensch in der Oberfläche auslösen soll (Antworten per Mail aus
  Tickets, [Mail 0.1](../../module/mail/roadmap/v0-1/index.md#sicherheits-review-vom-28102026)); die
  Vorschau des Portals nutzt denselben Baustein.

**Erledigt:** 28.10.2026.


✅ Neunte Runde (Link-Prüfung, mit [Desktop 1.0](../../module/desktop/roadmap/v1-0/index.md)). Die
Prüfung eines Links (`platform/link_probe.py`) und die Einbett-Prüfung des Desktops teilen sich nun
Bausteine: `without_secrets` (Abfrage und Anker gehen nicht hinaus) und `DeadlinePool` (eigener kleiner
Pool mit fester Gesamtfrist für die Anfrage). Die Prüfung ist je Konto gebremst und nur mit Sitzung
erreichbar (`/api/apps/links/check` in `SESSION_ONLY`). Tests: `platform/test_links.py`,
`platform/test_security_contract.py`.

**Erledigt:** 30.10.2026.

## Sicherheits-Review vom 30.10.2026

✅ Zehnte Runde (mit [Ticket 1.0](../../module/tickets/roadmap/v1-0/index.md)). Behoben im Core, je
mit Test:

- **Ereignis-Auswertungen je Konto:** `event_query.run(…, user=…)` und `kinds(…, user=…)` lesen nur
  Ereignisse aus Modulen, die das Konto sieht (`hidden_sources(user)`); bisher galt nur die Grenze
  der Unternehmen. Das KPI-Modul gibt das Konto mit. Beschrieben unter
  [Ereignisse](../../backend/ereignisse.md#ereignisspeicher). Test: `modules/kpi/backend/test_kpi.py`.
- **Formulare der Webseite:** `webforms.text` liest jeden Feldwert in fester Rechenzeit,
  `webforms.parse` lehnt zu tief Verschachteltes mit 400 ab statt mit einem Fehler 500. Tickets und
  Kampagnen nehmen beides; beschrieben unter [Webhooks](../../backend/registry.md#webhooks). Test:
  `modules/tickets/backend/test_webforms.py`.

**Erledigt:** 30.10.2026.

**Aus den Reviews von KI, Mail und Kunden-Portal (30.10.2026)** — was die Module brauchen und im Core
gebaut wird (offen):

- **Gemeinsame Bremsen:** Grenzen, die im Zwischenspeicher zählen (gleichzeitige Antworten der
  [KI](../../module/ki/roadmap/v1-0/index.md), einige Bremsen der Anmeldung im
  [Kunden-Portal](../../module/kunden-portal/roadmap/v1-0/index.md)), gelten je Arbeitsprozess. Ein
  gemeinsamer Cache (Datenbank-Cache von Django) oder `throttle.too_often` für alle.
- **Ziel einer Verbindung ändern:** wer Adresse oder „private Adressen erlauben“ einer Verbindung ändert,
  gibt das Geheimnis neu ein ([Mail](../../module/mail/roadmap/v0-2/index.md)).

✅ **Erledigt (7.11.2026):** Der Zwischenspeicher liegt in der Datenbank (`CACHES` → `core_cache`, Tabelle per
Migration `0034_cache_table`) – jede Bremse und jeder Zähler im Cache (KI, Kunden-Portal, Skript-Coach, KPI, KI in
Tickets) gilt jetzt für alle Arbeitsprozesse; in den Tests bleibt der Speicher-Cache (ein Prozess). Ändert man
Adresse, Host, Port, Verschlüsselung oder „private Adressen erlauben“ einer Verbindung mit gespeichertem
Geheimnis, verlangt der Server das Geheimnis neu (`connections_api._target`). Tests: `test_cache.py`,
`test_connections.py`.

## Erweiterungen nur in der Demo

Für [Dashboard 1.0](../../module/dashboard/roadmap/v1-0/index.md#noch-offen): die Beispiel-Widgets
(`dashboard.beispiele`) zeigen erfundene Zahlen und sollen nur auf einer Demo-Instanz
(`MODULSTACK_DEMO=1`) von selbst an sein. Vorschlag: `"demo_only": true` in `extension.json` — außerhalb
der Demo gilt die Erweiterung als aus, bis ein Administrator sie unter Einstellungen → Module
einschaltet. Der Core kennt dabei kein Modul; er liest nur das Feld.

✅ **Erledigt:** 30.10.2026 — strenger als vorgeschlagen: ohne `MODULSTACK_DEMO=1` (im Container
`WEBSUITE_DEMO=1`) ist eine Erweiterung mit `"demo_only": true` aus und lässt sich nicht einschalten.
Sie fehlt unter Einstellungen → Module, im Store und unter Über; Router, Tabellen, Zeitpläne,
Anbieter, MCP und die Beiträge im Frontend ruhen, weil `state.is_enabled()` für sie `False` sagt,
ganz gleich, was `modules.json` meldet. Auf der Demo ist sie wie jede andere von selbst an und
schaltbar. Erfundene Zahlen sollen auf einem echten Server gar nicht erst wählbar sein.
**Dateien:** `core/backend/registry/activation.py` (Feld `demo_only`, geprüft als `true`/`false`),
`state.py` (`is_enabled`, `listed_extensions`), `platform/modules_api.py`, `platform/info.py`, der
Store; `modules/dashboard/extensions/beispiele/extension.json` setzt es. **Tests:**
`test_modules_api.py` (ohne Demo aus, unsichtbar und nicht schaltbar; mit Demo an und schaltbar; Tabelle
und Zeitplan ruhen ohne Demo), `test_activation.py`, Store-Test. Beschrieben in [Funktionen als
Erweiterungen](../../konzept/erweiterungen.md#eine-erweiterung-bauen).

## Filter aus einem Link, Karten nach der Richtlinie

Für [Ticket 1.0](../../module/tickets/roadmap/v1-0/index.md#alle-tickets-einer-organisation) und
[CRM 0.9](../../module/crm/roadmap/v0-9/index.md#karten-an-der-organisation): die Karte „Tickets“ an der
Organisation verlinkt auf die gefilterte Liste, und die Karten der Seite sahen verschieden aus.

✅ **Erledigt:** 30.10.2026 —
- **Filter als Chip** in der [Datentabelle](../../frontend/datentabelle.md#filter): `chip: true` an einem
  Filter - nicht im Popover, sondern als Chip über der Liste mit Kreuz; „Filter zurücksetzen“ und die
  Zahl am Knopf lassen ihn aus (`activeChips`, `withoutMenuFilters`, `activeCount(state, config)`).
- **`/api/db`:** ein Filterwert, der nicht zur Spalte passt (`eq.abc` auf eine UUID oder Zahl), ist 400
  „Ungültiger Wert für …“ statt eines Fehlers 500.
- **Karte (`ui/card`) nach der [Designrichtlinie](../../frontend/designrichtlinie.md#flächen):**
  `CardTitle` ist `text-sm font-medium` (war `text-base` - die Ursache für die abweichenden Titel),
  `Card` `rounded-lg` mit `p-4 sm:p-5` und Abstand 4 (war `rounded-xl`, immer `p-4`). Die Seiten, die
  den Titel mit `text-base` überschrieben, setzen nichts mehr; die Anmeldung (Karte als einziger Inhalt)
  setzt den Titel wie einen Abschnitt (`text-lg font-semibold`), die App-Kacheln des Dashboards bleiben
  `text-lg`. Betroffen und geprüft: Anmeldung, Link-Anmeldung, Passwort, Dashboard, Seiten von Skript,
  Karten von Tickets, Mails, Kunden-Portal und Dokumenten im CRM.

**Dateien:** `core/frontend/design/data-table/dataTable.ts`, `DataTable.svelte`,
`core/frontend/i18n/messages/datatable.ts`, `core/backend/database/db_api.py` (`apply_filter`),
`core/frontend/design/ui/card/`. **Tests:** `dataTable.test.ts` („Filter als Chip“),
`test_db_api_filters.py::test_wert_der_nicht_zur_spalte_passt_ist_400`; im Browser
`modules/tickets/frontend/browser/tickets.browser.mjs`.

## Aufräumen, auch wenn eine Erweiterung aus ist

**Heute:** Die Dateien von Gesprächen (`crm.gespraeche`) und Bausteinen (`projekte.bausteine`) löscht
ein Empfänger an `post_delete`, verbunden über `connect_receiver(..., module=…)`. Ist die Erweiterung
aus, ruht er — wird dann eine Organisation endgültig gelöscht, gehen die Zeilen per Kaskade, die
Dateien bleiben auf der Platte. Gelöschtes muss aber weg (Datenschutz).

✅ **Erledigt:** 30.10.2026 — `connect_receiver(..., cleanup=True)`: der Empfänger läuft auch, wenn
Erweiterung oder Modul aus sind, solange das Modul installiert ist (`state.is_installed`, nicht unter
`removed`). Strikt nur für Aufräumen an `pre_delete`/`post_delete` — keine Funktion, keine Mails, kein
Netz, keine Ereignisse; ein Test lässt `cleanup=True` an anderen Signalen scheitern. Umgestellt: die
Datei-Empfänger von `crm.gespraeche` und `projekte.bausteine`; alle anderen Empfänger bleiben bei
„aus“ still. `state.py` speichert dafür den ganzen Zustand zwischen, nicht nur `disabled`.
**Dateien:** `core/backend/registry/__init__.py` (`connect_receiver`), `core/backend/registry/state.py`
(`is_installed`, `_cached_state`), `modules/crm/extensions/gespraeche/backend/apps.py`,
`modules/projekte/extensions/bausteine/backend/apps.py`. **Tests:** `test_receivers.py`
(`test_aufraeumen_laeuft_auch_wenn_aus`, `test_aufraeumen_nur_an_loesch_signalen`),
`test_gespraeche.py` und `test_bausteine.py` (`test_aus_organisation_endgueltig_geloescht_dateien_weg`:
Erweiterung aus, Organisation aus dem Papierkorb gelöscht, Dateien weg). Beschrieben in [Funktionen als
Erweiterungen](../../konzept/erweiterungen.md#aufräumen-auch-wenn-sie-aus-ist) und
[Registry](../../backend/registry.md#signale-von-modulen-und-erweiterungen).

## Nummern lesbar zeigen

**Heute:** Nummern nach dem [ID-Schema](../../module/crm/roadmap/v0-7/nummern.md) wie `O20417P1202PR8T3`
stehen als ein langes Wort vorn im Titel jedes Tickets und Projekts und als erste Spalte der Listen -
man versteht sie nicht und sieht den Namen erst dahinter.

✅ **Erledigt:** 30.10.2026 — Angezeigt wird eine Nummer mit Strichen zwischen den Gliedern
(`O20417-P1202-PR8-T3`), dezent und nie im Titel; gespeichert, verlinkt, exportiert, gemailt und
kopiert wird weiter die Form ohne Striche. Regel und Bausteine in der
[Designrichtlinie](../../frontend/designrichtlinie.md#nummern):

- **`RecordNumber`** (`core/frontend/design/RecordNumber.svelte`): die Nummer mit Strichen,
  `text-muted-foreground tabular-nums`; ein Klick kopiert sie ohne Striche (Toast), ebenso das
  Kontextmenü „Nummer kopieren“. In Links und anklickbaren Zeilen `copy={false}` (dann nur das
  Kontextmenü). **`formatNumber`** (`design/numbers.ts`) für Text, in den keine Komponente passt
  (Auswahllisten, Toasts, Dialogtitel); `formatParams` setzt die Striche in Meldungen der Glocke.
- **Suche:** `database/numbers.py` (`format_number`, `compact_number`, `number_condition`) nimmt die
  Striche wieder heraus - in der Suche der Kopfzeile (Tickets, Projekte, CRM, Leistungen) und in jeder
  Liste über `/api/db?q=` für Suchspalten `display_id`/`…__display_id`. Ein Treffer der Kopfzeile kann
  seine Nummer als `number` tragen; das App-Menü zeigt sie mit `RecordNumber`.
- **Umgestellt:** Ticket- und Projektseite (Titel nur der Name, Nummer in der Zeile darunter neben der
  Organisation), Ticket- und Projektliste (kleine Spalte hinter der Organisation), Organisation und
  Kontakt, Dubletten, Chronik, Zusammenführen und Aufteilen, Karten an der Organisation, Meine
  Aufgaben, Produkte, Auswahl von Organisation und Projekt, Rückverweise, Kunden-Portal (Anliegen,
  Projekte, Leistungen, Rechte), Bewertungsseite, Glocke, Suche der Kopfzeile. Eigene Tabellen behalten
  ihre Nummer (`FZ3`, ein Glied - die Regel lässt sie ohnehin gleich).

**Dateien:** `core/frontend/design/numbers.ts`, `RecordNumber.svelte`, `core/backend/database/numbers.py`,
`db_api.py` (`apply_search`), `platform/search.py`, `shell/AppLauncher.svelte`, `NotificationBell.svelte`,
die Suchen und Seiten der Module. **Tests:** `numbers.test.ts`, `test_numbers.py`,
`test_listen_abfragen.py::test_liste_findet_die_nummer_mit_strichen`,
`test_stufe7.py::test_suche_findet_nur_sichtbare`, `leistungen/backend/test_search.py`.

## Menü je Eintrag der Seitenleiste

**Heute:** Die Seitenleiste (`AppSidebarLayout`, `SideList`) zeigt nur Links. Wo ihre Einträge Daten der
Seite sind – die Bereiche einer Bausteinart –, ändert man Namen, Reihenfolge und Löschen nur über den
Kopf in der Mitte, nachdem man den Eintrag gewählt hat.

✅ **Erledigt:** 30.10.2026 — optional je Eintrag, ohne Angabe bleibt alles wie bisher
([Designrichtlinie](../../frontend/designrichtlinie.md#seitenrahmen)):

- **`SideItem.menu`** (`{ label, icon, onselect, disabled, destructive }`): ⋯-Knopf bei Hover und Fokus,
  am Touchgerät immer sichtbar; Rechtsklick öffnet dasselbe Menü (Milchglas aus `ui/`). In der Reihe am
  Handy öffnet **langes Tippen** das Menü; der Link öffnet sich dabei nicht.
- **`SideItem.onrename`:** „Umbenennen“ im Menü (oder F2) macht die Zeile zum Eingabefeld – Enter oder
  Verlassen übernimmt, Escape bricht ab, der Fokus kehrt zur Zeile zurück.
- **`SideGroup.onreorder(from, to)`:** Ziehen mit der Maus (Linie zeigt die Stelle), Alt + Pfeil hoch/runter
  und „Nach oben/unten“ im Menü; die neue Stelle wird angesagt (`aria-live`).
- Rote Einträge in Menüs (`variant="destructive"`) sind im Dunkeln heller (`destructive-subtle-foreground`),
  sonst fiel der Kontrast auf Milchglas unter 4,5:1 (axe).

**Dateien:** `core/frontend/shell/sideList.ts`, `SideList.svelte`, `SideItemMenu.svelte`, `SideRename.svelte`,
`sideActions.svelte.ts`, `AppSidebarLayout.svelte`, `design/ui/{dropdown,context}-menu/*-item.svelte`.
**Tests:** `sideList.test.ts` (Vitest), Browser-Test `bausteine.browser.mjs` (Umbenennen, Alt + Pfeil, Ziehen,
Entfernen, axe hell/dunkel bei 390 und 1280 px mit offenem Menü).

## Kontrast der Knöpfe beim Darüberfahren

**Heute:** Der primäre Knopf wird beim Darüberfahren durchscheinend (`bg-primary/80`) - die Fläche dahinter
hellt ihn auf, axe misst 3,57:1 statt 4,5:1. Browser-Tests mussten die Maus vor axe wegbewegen.

✅ **Erledigt:** 30.10.2026 — über Tokens, nicht je Seite:

- **`--color-primary-hover`** (`app.css`, `@theme inline`): der Knopf rückt beim Darüberfahren ein Stück von
  seiner Schrift weg - bei heller Schrift dunkler, bei dunkler heller. Die Gegenfarbe ist
  `--primary-foreground` mit umgekehrter Helligkeit, so gilt es für jeden Akzent, jede Markenfarbe und eigene
  Themes. `ui/button` (`default`) und `ui/badge` (Link) nehmen `hover:bg-primary-hover`.
- **Roter Knopf** (`destructive`): Schrift `destructive-subtle-foreground` statt `destructive` - vorher 4,2:1
  hell und 2,9:1 dunkel, jetzt über 4,5:1 in Ruhe und beim Darüberfahren.
- **Akzente:** Orange mit dunkler Schrift (weiße hatte 2,7:1 hell, 3,6:1 dunkel), Grün hell etwas dunkler
  (`0.53` statt `0.5885`, vorher 3,9:1).
- Der Browser-Test im Portal (`fragen.browser.mjs`) bewegt die Maus vor axe nicht mehr weg. `npm run a11y`
  tut es weiter: es prüft die Seite in Ruhe, nicht den Knopf, über dem die Maus nach einem `click` steht.

**Test:** Browser-Test `core/frontend/design/knopf-kontrast.browser.mjs` (`npm run test:browser -- --nur
core`) - jede Variante (primär, sekundär, rot, Rahmen, Geist) in Ruhe und beim Darüberfahren, hell und dunkel,
jeder Akzent: axe `color-contrast` ≥ 4,5:1.

## Dienste mit langer Laufzeit, Python-Pakete der Module

Für [Mail 0.2](../../module/mail/roadmap/v0-2/index.md#neue-post-sofort-idle) (30.10.2026):

- **Dienste:** Zeitpläne laufen kurz, gunicorn beantwortet Anfragen - ein Modul, das eine Verbindung halten
  muss (IMAP `IDLE`, später Websockets), hat keinen Platz. Vorschlag: `register_service(name, run,
  module=…)`, im Betrieb eine eigene systemd-Einheit bzw. ein eigener Container mit Neustart, Frist und
  Speichergrenze, aus mit dem Modul.
- **Python-Pakete:** Module haben `npm_dependencies`, aber keine Python-Pakete - `nh3` (HTML-Ansicht von
  Mail) steht darum in `core/backend/requirements.txt`. Vorschlag: `python_dependencies` in `module.json`,
  geprüft wie die npm-Pakete; Mail läuft ohne `nh3` weiter (nur Text).

Erledigt (8.11.2026): `register_service(name, run, module=…)`; betreut vom Prozess der Zeitpläne statt einer
eigenen Einheit (dieselbe Härtung, derselbe Neustart, im Container derselbe Dienst) – jeder Dienst in einem Faden,
an und aus mit dem Modul, Neustart mit wachsender Pause, Stand in `DATA_DIR/services.json`, sauberes Ende bei
SIGTERM ([Zeitpläne](../../backend/zeitplaene.md#dienste-mit-langer-laufzeit-core-138)). `python_dependencies` in
`module.json`, geprüft beim Installieren (`missing_python`) und von einem Test gegen `requirements.txt`; Mail nennt
`nh3`. Tests: `test_services.py`. Offen für Mail 0.2: der Dienst `mail.idle` selbst.

