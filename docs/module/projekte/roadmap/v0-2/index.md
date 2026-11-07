# Projekt 0.2 — Ansicht im Kunden-Portal

**Status:** ✅ fertig (19.10.2026). Braucht [Projekt 0.1](../v0-1/index.md); gebraucht von
[Kunden-Portal 0.3](../../../kunden-portal/roadmap/v0-3/index.md). Den Core 1.2 braucht es dafür
nicht (anders als geplant).

## Neu in dieser Version

- **Neu:** **Projekt im Portal zeigen:** „Im Kunden-Portal zeigen“ am Projekt – Kunden der Organisation sehen dann Stand, Termine, Fortschritt und Meilensteine.

| Punkt | Status |
|---|---|
| Schalter `portal_visible` am Projekt, Vorgabe aus | ✅ |
| `modules/projekte/public/`: `customer_projects(organisation)`, `customer_project(organisation, id)` – nur sichtbare Projekte dieser Organisation, ohne Aufgaben und Personen | ✅ |
| Bezug zu Tickets | ○ verschoben nach 0.3 |

✅ **Erledigt** (19.10.2026): Feld `portal_visible` (Migration `0002`), Schalter auf der
Detailseite mit Tooltip, was der Kunde sieht. `public/` prüft Organisation und Sichtbarkeit
selbst, damit es beim Aufrufer nicht vergessen werden kann; ein fremdes oder verborgenes Projekt
ergibt `ProjectNotFound`. Fortschritt als Zahl der erledigten und aller Aufgaben, die Aufgaben
selbst bleiben intern. Test im Kunden-Portal (`test_portal.py`).
