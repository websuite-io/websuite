# Leistung mit großen Daten

Listen sollen auch bei einem großen Kunden flüssig bleiben. Der Leistungstest legt dafür Demo-Daten
in großer Menge an und misst die Wege, die die Module anmelden. Plan und Stand:
[Core 1.3.8](../roadmap/v1-3-8/index.md#leistung-mit-großen-daten).

## Laufen lassen

```bash
npm run leistung -- --scale 1000            # 50 000 Organisationen, 100 000 Tickets, 20 000 Projekte
npm run leistung -- --scale 100 --behalten  # Datenordner danach behalten (Pfad steht in der Ausgabe)
MODULSTACK_LEISTUNG_DIR=<ordner> npm run leistung -- --nur-messen   # nach einer Änderung neu messen
```

`core/tools/leistung.sh` legt einen eigenen `MODULSTACK_DATA_DIR` an, migriert, setzt
`MODULSTACK_DEMO=1` und ruft `manage.py leistungstest`; danach löscht es den Ordner. In den
Datenordner der Entwicklung (`core/data`) oder ohne Demo-Instanz schreibt der Test nie
(`platform/load_test.py`, `require_throwaway`).

Zwei Schritte:

1. **Erzeugen:** die Demo-Anbieter der eingeschalteten Module (`register_demo_data`) mit Faktor
   (`DemoContext.scale`). CRM, Tickets und Projekte legen zusätzlich Masse an (`bulk_create`, Ereignisse
   über `event_log.record_many`).
2. **Messen:** jeder Messpunkt (`register_load_check`) wird als Administrator mehrmals aufgerufen; die
   Tabelle zeigt den Median der Zeit und die Zahl der Datenbank-Abfragen gegen die Grenzen des Moduls.
   `--grenzen <datei>` überschreibt sie je Name. Ein Punkt über einer Grenze endet mit Fehlercode 1.

## Messpunkte anmelden

```python
from core.backend.registry import register_load_check

register_load_check(module="crm", name="crm.organizations.list", label="CRM: Organisationen (Liste, 500)",
                    path="/api/db/crm_organizations?select=*&order=name&limit=500",
                    max_ms=1000, max_queries=15)
```

`path` darf eine Funktion sein, die aus dem erzeugten Bestand eine Adresse baut (eine Organisation
mit vielen Dubletten). Die Grenzen stehen im Plan für 1.0 des Moduls. Die Messpunkte liegen je Modul
in `backend/loadchecks.py` (CRM, Tickets, Projekte, KPI, Webseiten …); der Core misst die Suche über alle Module.

## Ergebnis vom 29.10.2026

Faktor 1000 auf SQLite (Entwicklungsrechner), erzeugt in 90 s: 50 030 Organisationen, 50 057
Kontakte, 200 240 Chronik-Einträge, 100 026 Tickets mit 200 110 Ereignissen, 20 025 Projekte mit 60 078
Aufgaben. Gemessen nach dem Bündeln der verknüpften Spalten (unten); in Klammern die Abfragen vom ersten
Lauf am selben Tag.

| Messpunkt | Zeit (ms) | Grenze | Abfragen | Grenze |
|---|---|---|---|---|
| Suche über alle Module | 66 | 1 500 | 12 | 40 |
| CRM: Organisationen (Liste, 500) | 82 | 1 000 | 9 | 15 |
| CRM: Organisationen ab Zeile 10 000, mit Zahl | 229 | 1 000 | 10 | 15 |
| CRM: Filter Status und Ort | 29 | 1 000 | 10 | 15 |
| CRM: Suche in der Liste | 130 | 1 000 | 11 | 15 |
| CRM: Kontakte (Liste, 500) | 66 | 1 000 | 9 (510) | 15 |
| CRM: Kontakte einer Organisation | 2 | 300 | 9 | 15 |
| CRM: Chronik einer Organisation | 52 | 300 | 8 | 15 |
| CRM: Dubletten einer Organisation | 68 | 1 000 | 17 | 20 |
| CRM: alle Dubletten | 930 | 5 000 | 14 | 20 |
| CRM: Export Organisationen in Berlin (CSV) | 873 | 10 000 | 12 | 30 |
| Tickets: Liste (offen, 50, mit Zahl) | 234 | 1 000 | 10 (60) | 15 |
| Tickets: Filter Priorität und Zuständig | 151 | 1 000 | 10 (60) | 15 |
| Tickets: Suche in der Liste | 303 | 1 000 | 11 (61) | 15 |
| Tickets einer Organisation | 37 | 300 | 9 | 15 |
| Tickets: Verlauf eines Tickets | 2 | 300 | 8 | 15 |
| Tickets: Export (CSV, offen, hohe Priorität) | 2 148 | 15 000 | 11 | 30 |
| Projekte: Liste (laufend, 50, mit Zahl) | 21 | 1 000 | 10 (60) | 15 |
| Projekte: Suche in der Liste | 81 | 1 000 | 11 (61) | 15 |
| Projekte: Aufgaben eines Projekts | 1 | 300 | 8 | 15 |
| KPI: Erste Antwort (90 Tage) | 665 | 3 000 | 9 | 20 |
| KPI: Lösungszeit (90 Tage) | 371 | 3 000 | 9 | 20 |
| KPI: Vertriebstrichter (90 Tage) | 5 | 3 000 | 12 | 20 |

**Alle Messpunkte liegen unter ihren Grenzen**, bei der Zeit und bei der Zahl der Abfragen; die Listen
unter rund 300 ms.

**Behoben mit dem Test:** Der Export lud verknüpfte Spalten (`organization.name` …) mit einer Abfrage je
Zeile; bei 50 000 Zeilen dauerte das Minuten. `platform/list_export.py` holt sie jetzt über
`select_related` (`related_paths(table)` aus `column_source`) in einer Abfrage, mit Test; ein zu großer
Export scheitert, bevor 50 001 Zeilen geladen sind.

## Ergebnis vom 30.10.2026 (Tickets 1.0)

Derselbe Lauf (Faktor 1000, SQLite) mit den neuen Wegen der Tickets: 100 022 Tickets, davon 78 900 offen,
eine Organisation mit 5 000 Anliegen (aus dem Kunden-Portal).

| Messpunkt | Zeit (ms) | Grenze | Abfragen | Grenze |
|---|---|---|---|---|
| Tickets: Liste (offen, 50, mit Zahl) | 238 | 1 000 | 10 | 15 |
| Tickets: Filter Priorität und Zuständig | 148 | 1 000 | 10 | 15 |
| Tickets: Suche in der Liste | 282 | 1 000 | 11 | 15 |
| Tickets einer Organisation (offen, 50, mit Zahl) | 51 (vorher alle: 438) | 300 | 10 | 15 |
| Tickets einer Organisation (erledigt, 50, mit Zahl) | 44 | 300 | 10 | 15 |
| Tickets: Verlauf eines Tickets | 1 | 300 | 8 | 15 |
| Tickets: Export (CSV, offen, hohe Priorität) | 2 027 | 15 000 | 11 | 30 |
| Tickets: Fristen speichern (`tickets.sla.save`) | 16 | 1 000 | 15 | 30 |
| Portal: alle Anliegen der Organisation | 158 | 1 500 | 13 | 20 |

Die Zeitpläne misst der Test nicht über HTTP; von Hand im behaltenen Datenordner
(`MODULSTACK_LEISTUNG_DIR`): `tickets.sla.refresh` rechnet nach dem Speichern 41 300 geänderte
Fälligkeiten in 9 s (alle 78 900 in rund 17 s, Schübe zu 500); `tickets.sla` braucht 3,0 s mit 43
Abfragen (vorher 4,3 s, alle offenen Tickets auf einmal im Speicher).

**Behoben mit dem Test:** Die Karte „Tickets“ an der Organisation lud alle ihre Tickets; sie lädt offene und
erledigte je die neuesten 50 mit der Zahl aller. Der Zeitplan der Fristen rechnet nur Tickets mit offener
Frist, in Schüben nach Kennung und nur mit den nötigen Spalten ([Ticket 1.0](../module/tickets/roadmap/v1-0/index.md#leistungstest-vom-30102026)).

## Ergebnis vom 30.10.2026 (Skript)

Derselbe Lauf (Faktor 1000, SQLite), alle Messpunkte grün. Zwei der Skripte waren rot:

| Messpunkt | vorher | nachher | Grenze | Abfragen |
|---|---|---|---|---|
| Skripte: Liste (`scripts.list`) | Status 400 | 55 ms | 1 000 | 9 |
| Skripte: Lernstand je Skript (`scripts.overview`) | 1 125 ms | 88 ms | 1 000 | 10 |

**Ursache:** Die Demo-Daten legten alle 99 900 Skripte bei der Leitung an. Die Liste lädt alle eigenen
und geteilten Skripte eines Kontos auf einmal; über 10 000 Zeilen lehnt `/api/db` ab (400). Ein Mensch
mit 100 000 Skripten ist kein Fall; jetzt hat die Leitung höchstens 2 000 (das Vierfache des Ziels für
1.0), der Rest liegt bei stillgelegten Konten `leistung-skripte-…` — der Bestand bleibt gleich groß.
**Schneller:** `/api/scripts/overview` zählt die Abschnitte je Skript in der Datenbank und holt nur die
geübten mit ihren Werten, statt jeden Abschnitt nach Python zu laden (mit allen 100 000 Skripten sichtbar:
2,5 s → 1,1 s). Die Liste der Skripte lädt dabei wieder auch die geteilten (die Ansicht „Geteilt“ war
leer). Tests: `modules/scripts/backend/test_demo.py`, `test_team.py`.

## Ergebnis vom 30.10.2026 (Webseiten)

Derselbe Lauf (Faktor 1000, SQLite, erzeugt in 158 s, alle Messpunkte aller Module grün) mit den
Messpunkten der Webseiten (`modules/webseiten/backend/loadchecks.py`): 1 006 Seiten mit 24 576 Prüfungen
im Verlauf (die Demo-Masse legt je Faktor eine Seite mit 24 Prüfungen an, `demo.py`).

| Messpunkt | Zeit (ms) | Grenze | Abfragen | Grenze |
|---|---|---|---|---|
| Webseiten: Liste (50, mit Zahl) | 3 | 1 000 | 8 | 15 |
| Webseiten: Filter Status (nicht erreichbar) | 3 | 1 000 | 8 | 15 |
| Webseiten: Suche in der Liste | 2 | 1 000 | 8 | 15 |
| Webseiten: alle Seiten (Widget) | 30 | 2 000 | 7 | 15 |
| Webseiten: Verlauf einer Seite | 2 | 300 | 7 | 15 |
| Suche über alle Module (jetzt mit den Webseiten) | 378 | 1 500 | 27 | 40 |

Nichts zu beheben. Die Prüfung der Erreichbarkeit nach Zeitplan misst der Test nicht (sie geht nach
außen); das bleibt ein Punkt im [Plan für 1.0](../module/webseiten/roadmap/v1-0/index.md).

## Ergebnis vom 30.10.2026 (Kampagnen und Leistungen)

Derselbe Lauf (Faktor 1000, SQLite) mit den neuen Messpunkten: 50 035 Einsendungen auf 200 Kampagnen
über ein Jahr (`modules/kampagnen/backend/demo.py`, `bulk`), 40 017 Leistungen und 308 Produkte
(`modules/leistungen/backend/demo.py`, `bulk`). Alle Messpunkte grün.

| Messpunkt | Zeit (ms) | Grenze | Abfragen | Grenze |
|---|---|---|---|---|
| Kampagnen: Übersicht je Kampagne (90 Tage) | 516 (vorher 993) | 1 500 | 15 | 20 |
| Kampagnen: Übersicht je Quelle (ein Jahr) | 1 149 (vorher 1 862) | 2 000 | 15 | 20 |
| Kampagnen: Einsendungen (50, mit Zahl) | 45 | 1 000 | 9 | 15 |
| Kampagnen: Einsendungen einer Kampagne | 33 | 1 000 | 9 | 15 |
| Kampagnen: Suche in den Einsendungen | 138 | 1 000 | 9 | 15 |
| Kampagnen: Formulare | 2 | 300 | 8 | 15 |
| Leistungen: Liste (50, mit Zahl) | 119 | 1 000 | 10 | 15 |
| Leistungen: Filter Status und Zahlungsart | 63 | 1 000 | 10 | 15 |
| Leistungen: Suche in der Liste | 176 | 1 000 | 11 | 15 |
| Leistungen einer Organisation | 13 | 300 | 9 | 15 |
| Leistungen: eine Leistung öffnen | 2 | 300 | 9 | 15 |
| Leistungen: Katalog (Liste, 50, mit Zahl) | 2 | 500 | 9 | 15 |
| Leistungen: Katalog zum Auswählen (alle) | 6 | 500 | 8 | 15 |
| Suche über alle Module (mit KI, Kunden-Portal, Kampagnen, Leistungen) | 350 | 1 500 | 27 | 40 |

**Behoben mit dem Test:** Die Übersicht der Kampagnen suchte die erste Einsendung jeder Organisation, indem
sie alle Einsendungen als Objekte lud — bei 50 000 rund 600 ms allein dafür. `first_touches` in
`overview.py` liest sie jetzt als Tupel und nur bis zum Ende des Zeitraums (rund 250 ms); Test
`test_uebersicht_erster_kontakt_vor_dem_zeitraum_zaehlt_nicht`. Den Rest der Jahresansicht (rund 900 ms)
braucht `organization_outcomes` im CRM für 50 000 Organisationen — behoben am selben Tag
([unten](#ergebnis-vom-30102026-übersicht-der-kampagnen)).

Die Suche über alle Module braucht mit allen Anbietern 350 ms (am 29.10. mit drei Anbietern 66 ms); am
meisten die Tickets (rund 130 ms) und die Leistungen (rund 80 ms, Name der Organisation über 40 000
Leistungen).

## Ergebnis vom 30.10.2026 (Übersicht der Kampagnen)

Derselbe Lauf (Faktor 1000, SQLite, 50 035 Einsendungen, zwei Unternehmen), vorher und nachher im selben
Datenordner gemessen.

| Messpunkt | vorher (ms) | nachher (ms) | Grenze | Abfragen |
|---|---|---|---|---|
| Kampagnen: Übersicht je Kampagne (90 Tage) | 555 | 463 | 1 500 | 15 → 13 |
| Kampagnen: Übersicht je Quelle (ein Jahr) | 1 236 | 683 | 2 000 | 15 → 13 |

**Ursache:** `organization_outcomes` des CRM bekam die Kennungen der ersten Kontakte als Liste — je
Unternehmen 25 000 — und band sie in drei Abfragen als Parameter ein. Die Datenbank brauchte dafür rund
100 ms; der Rest (rund 750 ms) ging im Aufbereiten der Parameter verloren (jede Kennung als UUID geprüft und
umgewandelt). **Schneller:** `organization_outcomes` nimmt auch eine Abfrage, die Kennungen liefert, und
lässt sie als Unterabfrage in der Datenbank; den Stand im anderen Unternehmen (`OrganizationState`) holt
es in derselben Abfrage (`Subquery`), die Termine in einer zweiten. Die Übersicht gibt je Unternehmen
die Organisationen mit einer Einsendung im Zeitraum (`overview.py`) — gezählt wird weiter nur der erste
Kontakt. Ein Index war nicht nötig (die Abfrage selbst braucht rund 20 ms). Ein `Exists` je Organisation
für die Termine war auf SQLite viel langsamer (es nahm den Index des Unternehmens statt der Organisation)
und blieb draußen.

**Gleiches Ergebnis:** alle Zeilen und Summen für 30, 90 und 365 Tage, je Kampagne und je Quelle, vorher
und nachher verglichen; Tests `test_organization_outcomes_mit_abfrage_wie_mit_liste` (CRM) und
`test_uebersicht_je_unternehmen_wie_mit_liste` (Kampagnen). Den Rest der Jahresansicht braucht die
Suche nach dem ersten Kontakt (rund 250 ms, 50 000 Einsendungen als Tupel); ein Zwischenspeicher lohnt
dafür nicht.

## Verknüpfte Spalten in `/api/db`

`/api/db/<tabelle>` las verknüpfte Spalten (`Table.column_source`, etwa der Name der Organisation am
Kontakt oder am Ticket) beim Ausgeben je Zeile nach (`serialize` → `resolve`): eine Abfrage je Zeile und
Verknüpfung — 500 Kontakte, 510 Abfragen. Seit
[Core 1.3.8](../roadmap/v1-3-8/index.md#verknüpfte-spalten-in-apidb-in-einer-abfrage) nimmt
`list_rows` in `database/db_api.py` `select_related(*related_paths(table))` wie der Export
(`related_paths` liegt in `database/tables.py`); Anlegen und Ändern bündeln über
`prefetch_related_objects` in `out()`. Geladen wird dasselbe wie vorher am einzelnen Objekt (der
Basis-Manager des verknüpften Modells) — Unternehmen, Papierkorb und Spalten-Rechte (`hidden_columns`)
gelten unverändert für die Zeilen der Liste. Die Tests `test_listen_abfragen.py` in CRM, Tickets und
Projekte prüfen gleich viele Abfragen für 3 und 30 Zeilen und dieselben Werte wie je Zeile.
