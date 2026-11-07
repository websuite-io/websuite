# CRM 0.1 — lokal, ohne NocoDB

**Status:** ✅ fertig (12. Oktober 2026). Braucht Core 0.7 und die Punkte aus
[Core 0.8](../../../../roadmap/v0-8/index.md), die dafür mitgebaut wurden: gemeinsame
Tabellen, Filter und Blättern in `/api/db`, die UI-Bausteine, `crm` in `RESERVED_IDS` und
der Anfang des Handy-Rahmens. Die mobile Lead-Liste mit Anruf-Knopf ist am Handy erst mit
dem Server aus [Core 1.1](../../../../roadmap/v1-1/index.md) prüfbar.

Ein zweiter Hauptbereich neben den Skripten, zuerst ganz ohne NocoDB. Was das Modul tut,
steht unter [CRM](../../index.md).

| Punkt | Aufwand | Status |
|---|---|---|
| [CRM, lokal ohne NocoDB](#crm-lokal-ohne-nocodb) | 5–8,5 Tage | ✅ |
| [Lead-Liste am Handy](#lead-liste-am-handy) | — | ✅ (am Handy erst mit Core 1.1 prüfbar) |
| [Was dem CRM-Plan noch fehlt](#was-dem-crm-plan-noch-fehlt) | — | ✅ |

## CRM, lokal ohne NocoDB

✅ **Erledigt:** Modul `modules/crm/` (Django-Label `crm`, `depends_on: ["scripts"]`), im
Produkt eingeschaltet. Aus der [Funktionsliste](../funktionsliste.md):

- **[1](../funktionsliste.md#1-hauptnavigation-skripte--crm) Hauptnavigation** — erledigt
  durch die Seitenleiste: das Modul meldet sich mit drei Unterpunkten an.
- **[2](../funktionsliste.md#2-skriptsorte-telefon--oder-videoskript) Skriptsorte** —
  `Script.kind` (`phone`/`video`) im Skript-Modul, Migration `0012`, Auswahl im Editor; ein
  Videoskript hat keine Kette, die Anrufansicht bietet nur Telefonskripte an.
- **[9](../funktionsliste.md#9-crm-datenmodell-organisation-kontakt-und-lead) Datenmodell** —
  Organisation, Kontakt, Lead mit echten Fremdschlüsseln, gemeinsam für alle Konten,
  `display_id` nach dem ID-Schema, Abgleichfelder für NocoDB.
- **[13](../funktionsliste.md#13-aktivitäten--und-chronikmodell) Aktivitäten und Chronik** —
  Anruf, E-Mail, Notiz, Statuswechsel, Änderung, angelegt; Statuswechsel und Änderungen
  schreibt der Server selbst, mit Autor.
- **[10](../funktionsliste.md#10-filteroperatoren-und-blättern-in-der-api) Filter und
  Blättern** — im Core, siehe [Core 0.8](../../../../roadmap/v0-8/index.md#filter-und-blättern-in-apidb).
- **[11](../funktionsliste.md#11-lead-liste-mit-filtern-suche-sortierung) Lead-Liste** —
  Suche, Filter, Sortierung, Spaltenwahl, Mehrfachauswahl (Status, Zuteilung), Blättern.
- **[12](../funktionsliste.md#12-organisations--kontakt--und-lead-detailansichten)
  Detailansichten** — Organisation, Kontakt, Lead, alles verlinkt.
- **[19](../funktionsliste.md#19-anrufansicht-am-desktop) Anrufansicht** — Telefonskript über
  `modules/scripts/public/`, laufende Zeit, Ergebnis als ein Chronik-Eintrag.

Tests: `modules/crm/backend/test_*.py` (gemeinsame Sicht, Kennungen, Chronik, Telefon,
Sicherung, Demo) und `modules/crm/frontend/lib/*.test.ts`.

**Nicht in 0.1:** gespeicherte Filter und ODER-Filtergruppen, KPI und Funnel,
Power-Dialer, die QR-Übergabe der Nummer ([Punkt 4](../funktionsliste.md#4-nummernübergabe-desktop--handy)).

## Lead-Liste am Handy

✅ **Erledigt:** `/crm/handy` — offene Leads, am längsten nicht angerufen zuerst, mit Suche
und grossem `tel:`-Knopf ([Punkt 3](../funktionsliste.md#3-mobile-lead-ansicht-mit-anruf-knopf)).
Die Nummer wird nach der [Telefonregel](../../telefonnummern.md) aus ihren Teilen
zusammengesetzt. Den Rahmen (`viewport-fit`, Safe Area) liefert
[Core 0.8](../../../../roadmap/v0-8/index.md#der-rahmen-fürs-handy). Am echten Handy prüfbar
erst mit dem Server.

## Was dem CRM-Plan noch fehlt

✅ **Erledigt** — beim Prüfen gefunden, in keinem der 27 Punkte enthalten:

- **Demo-Daten** — `manage.py crm_demo --user <name>`.
- **Telefonnummer-Dokumentation** — gab es nicht; neu unter [Telefonnummern](../../telefonnummern.md),
  als Annahme gekennzeichnet.
- **`marker` und `table`** — im Core; die Data Table ohne TanStack, weil am Server gefiltert
  und geblättert wird.
- **Dialog** — Formulare als `Sheet`, Löschen über `ConfirmDialog`.
- **Sicherungsbeitrag** — `CrmBackup`: exportiert alles, liest nur Fehlendes ein, „Alles
  ersetzen“ löscht keine gemeinsamen Daten.
