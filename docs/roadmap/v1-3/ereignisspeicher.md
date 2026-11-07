# Ereignisspeicher

**Stand:** Plan vom 22. Oktober 2026; die Basis ist gebaut. Gehört zu [Core 1.3](index.md).

**Gewünscht (Dustin, 22.10.2026):** Alles, was in der WebSuite und den angebundenen Apps
geschieht, wird festgehalten — nicht nur Abläufe im ERP, auch Ausfälle von Apps. Was später
ausgewertet wird, steht heute nicht fest: in der Oberfläche klickt man es sich zusammen (Trichter,
Zeitreihe, Liegezeit …), auch für Fragen wie „wie lange liegt ein Teil auf dem Posten, wie oft wird
nachgekauft, wo entstehen Engpässe“. Darauf setzen zwei Module auf: **[KPI](../../module/kpi/index.md)**
(Auswertungen) und die **[Zeiterfassung](../../module/zeiterfassung/index.md)** (Tagesspur je
Mitarbeiter).

```
  CRM · Tickets · Projekte · ERPNext · Libre Workspace · Webseiten · Aufgaben des Core
                              │  Ereignisse
                              ▼
        Ereignisspeicher (Core, `core_eventrecord`) — allgemein, ohne festes Schema
               │                                   │
          Modul KPI                          Modul Zeiterfassung
   Auswertungen zusammenklicken,           Tagesspur (nur die Person selbst),
   optional als Widget aufs Dashboard      bestätigen → Zeiteinträge
```

## Entschieden (22.10.2026)

- **Ein Speicher, zwei Module.** KPI und Zeiterfassung lesen aus demselben Speicher; erfasst wird
  nichts doppelt. Getrennt, weil Zweck und Rechte verschieden sind: KPI wertet Abläufe und Teams
  aus, die Zeiterfassung enthält Personaldaten für die Abrechnung.
- **Allgemein:** feste Felder sind nur Zeit, Quelle, Art, Bezug und wer; alles Weitere steht frei
  in `properties`. Gesammelt wird, bevor die Fragen feststehen.
- **Widgets aufs Dashboard sind optional** — jede Auswertung hat ihre Seite im Modul KPI.

## Ein Ereignis

| Feld | Bedeutung | Beispiel |
|---|---|---|
| `at` | wann | 22.10. 13:02:11 |
| `source` | wer meldet: `core`, Modul, Erweiterung | `crm`, `core` |
| `kind` | was geschah, mit der Quelle vorn | `crm.lead.created`, `core.schedule.failed` |
| `subject_type`, `subject_id` | woran — der Vorgang für Trichter und Liegezeit | `crm.lead` / `42`, `core.schedule` / `crm.nocodb_sync` |
| `actor` | wer gehandelt hat, leer beim System | Anna |
| `properties` | alles Weitere, frei | `{"status_to": "kunde", "dauer_s": 95}` |

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Tabelle `core_eventrecord` (PostgreSQL, JSON frei, Indizes auf Art/Zeit, Bezug, Person) | Stunden | ✅ |
| Jedes Ereignis der Module (`events.emit`) landet im Speicher, mit Bezug aus dem Namen und dem handelnden Konto; nach außen (Webhook) geht weiter nur `data` | Stunden | ✅ |
| `event_log.record()` für Quellen ohne Webhook; wirft nie | Stunden | ✅ |
| Erste Ausfälle: Aufgaben des Core und der Module scheitern (`core.schedule.failed`) und laufen wieder (`core.schedule.recovered`) | Stunden | ✅ |
| Aufbewahrung `MODULSTACK_EVENT_LOG_DAYS` (Vorgabe 400 Tage), Aufgabe `core.events.cleanup` täglich; `forget(bezug)` für Löschwünsche | Stunden | ✅ |
| Quelle **Apps**: Zustand der Apps von Libre Workspace alle 5 Minuten, jeder Wechsel (`libreworkspace.app.health_changed`, auch die Erweiterung selbst) | ½ Tag | ✅ |
| Quelle **Webseiten**: jeder Wechsel der Erreichbarkeit (`webseiten.site.status_changed`, von/nach); Zertifikat läuft ab offen | ½ Tag | ✅ Erreichbarkeit |
| Quelle **ERPNext**: Lagerbewegungen, Bestellungen, Fertigung, Lieferungen über Webhooks von Frappe ([ERPNext als Rückgrat](../../module/frappe/roadmap/v0-1/erpnext-rueckgrat.md)) | 2–3 Tage | ○ |
| Mehr Ereignisse aus den Modulen: Projekte (angelegt, Status gewechselt, Aufgabe erledigt) ✅; Anruf mit Dauer und Ergebnis, Angebot erstellt offen | je Stunden | 🚧 |
| **Datenkatalog**: Einstellungen → Module und Apps → „Daten“ an jedem Modul und jeder Erweiterung (auch auf deren Einstellungsseite) — Ereignisse mit Feldern, Anzahl und letztem Zeitpunkt, Tabellen mit Spalten, Verbindungen, Aufgaben, Schnittstellen (`platform/data_catalog.py`, `GET /api/modules/<id>/data`, nur Admins) | ½ Tag | ✅ |
| Ausfälle als **angemeldete Ereignisse** (`core.schedule.failed`/`recovered`, `webseiten.site.status_changed`, `libreworkspace.app.health_changed`) über `events.notify` (wirft nie) — stehen im Katalog und gehen auch als Webhook hinaus, etwa an n8n | Stunden | ✅ |
| Lesen für das Modul KPI: Abfragen nach Art, Zeitraum, Bezug, Eigenschaft (Zählen, Summe, Schnitt, Abstand zweier Arten je Bezug) mit Rechten | 2–3 Tage | ✅ |

✅ **Erledigt** (22.10.2026): die Basis — `EventRecord` (`platform/models.py`, Migration
`0013_event_record`), `platform/event_log.py`, Anschluss an `events.emit` und an die Aufgaben
(`schedules.run`), Aufräum-Aufgabe. Tests: `platform/test_event_log.py` (auch: ein Lead, im CRM
angelegt, steht mit Konto im Speicher; der Webhook bleibt ohne Konto). Ab jetzt wird gesammelt.

✅ **Erledigt** (22.10.2026): Lesen — `platform/event_query.py` rechnet Zeitreihe, Trichter,
Liegezeit, Häufigkeit und Liste aus einer Beschreibung (JSON); Personen (`actor`) nur, wenn der
Aufrufer es erlaubt. Genutzt vom [Modul KPI](../../module/kpi/index.md).

## Offen

- **Aufbewahrung:** 400 Tage als Vorgabe — reicht für den Vergleich mit dem Vorjahr. Länger nur
  mit gutem Grund (Datensparsamkeit).
- **Personenbezug:** `properties` übernimmt heute `data` der Ereignisse (dort stehen auch Namen).
  Wird eine Person gelöscht, fallen ihre Zeilen mit `forget()`; ob die Module das beim Löschen
  selbst aufrufen, entscheidet ihr Löschweg.
- **Wer sieht was:** im Modul KPI Ergebnisse zusammengefasst; einzelne Personen nur mit eigenem
  Recht. Gibt es einen Betriebsrat, gehört die Auswertung nach Personen vorher dorthin
  (Leistungs- und Verhaltenskontrolle).
- **Menge:** PostgreSQL trägt viele Millionen Zeilen; wird es mehr, lässt sich der Speicher
  tauschen (Partitionen, TimescaleDB, ClickHouse), ohne die Oberfläche zu ändern.
