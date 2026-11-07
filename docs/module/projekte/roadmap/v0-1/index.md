# Projekt 0.1 — Projekte und Aufgaben

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.0.2 (gemeinsame Tabellen, Datentabelle, Beiträge zu
Seiten anderer Module) und [CRM 0.1](../../../crm/roadmap/v0-1/index.md).

## Neu in dieser Version

- **Neu:** **Neue App Projekte:** die App **Projekte** — Projekte an einer Organisation mit Status, Verantwortlichem, Beginn und Fälligkeit, Liste mit Filtern und Fortschritt.
- **Neu:** **Aufgaben und Meilensteine:** Aufgaben und Meilensteine im Projekt: abhaken, anlegen, löschen.
- **Neu:** **Projekte im CRM:** auf der Seite einer Organisation im CRM stehen ihre Projekte; dort legt man auch neue an.

| Punkt | Status |
|---|---|
| Modul `modules/projekte/` (`depends_on: ["crm"]`), gemeinsame Tabellen | ✅ |
| Projekt, Aufgabe, Meilenstein; Kennung nach dem ID-Schema des CRM | ✅ |
| Liste, Detailseite, Projekte auf der Seite der Organisation | ✅ |
| Sicherungsbeitrag, MCP-Werkzeuge | ✅ |

**Fertig, wenn** zu einer Organisation ein Projekt mit Aufgaben angelegt und abgehakt werden kann.

✅ **Erledigt** (19.10.2026):

- Modul `modules/projekte/` (Label `projekte`, `depends_on: ["crm"]`), im Produkt eingeschaltet.
  Modelle `Project` (Kennung `O{id}PR{n}`, eindeutig je Organisation), `Milestone`, `Task`
  (ein Meilenstein eines anderen Projekts wird abgelehnt). Organisation als Fremdschlüssel auf
  `crm.Organization`, importiert wird aus dem CRM nichts.
- Liste, Detailseite mit `TaskList`, Beitrag `OrganizationProjects` zu `crm.organization`.
- Sicherung (`backup_io.py`) und MCP-Werkzeuge (`mcp_tools.py`) nach dem Muster der Tickets.
- Tests: `backend/test_projekte.py`, `frontend/lib/status.test.ts`.
- **Entschieden:** Aufgaben im Modul, Nextcloud Deck später; kein Import aus NocoDB in 0.1.

