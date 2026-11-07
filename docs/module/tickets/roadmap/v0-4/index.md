# Ticket 0.4 — Tickets aus NocoDB

**Status:** ○ geplant. Braucht Core 1.0.2 und [CRM 0.3](../../../crm/roadmap/v0-3/index.md)
(NocoDB über die Einstellungen).

Die NocoDB des Vertriebs hat eine Tabelle „Tickets“ (im CRM gespiegelt unter NocoDB → Tickets,
83 Zeilen am 19.10.2026). Diese Zeilen sollen echte Tickets werden.

| Punkt | Status |
|---|---|
| Haken im Abgleich des CRM, an dem sich ein anderes Modul für eine Tabelle anmeldet (Punkt der CRM-Roadmap) | ○ |
| Zuordnung der Spalten (Titel, Beschreibung, Status, Organisation) in den Einstellungen, wie bei den Leads | ○ |
| Organisation über die Verknüpfung zum Lead; `external_id` gegen doppeltes Anlegen | ○ |

**Fertig, wenn** ein Abgleich die Tickets aus NocoDB als Tickets mit Organisation anlegt und ein
zweiter Lauf nichts doppelt anlegt.

## Als Erweiterung

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| Diese Version als Erweiterung **`tickets.nocodb`** bauen, nicht im Modul; sie meldet sich beim Anbieter-Haken in `modules/crm/public/` an (`depends_on: ["crm"]` in der Erweiterung) - abhängig von `crm.nocodb` ([CRM 0.7](../../../crm/roadmap/v0-7/index.md#funktionen-als-erweiterungen)) | ○ |
