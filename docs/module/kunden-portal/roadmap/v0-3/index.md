# Kunden-Portal 0.3 — Projektstand

**Status:** ✅ fertig (19.10.2026). Braucht [Projekt 0.2](../../../projekte/roadmap/v0-2/index.md).

## Neu in dieser Version

- **Neu:** **Projekte im Portal:** Kunden sehen im Portal die Projekte ihrer Organisation, die das Team freigegeben hat – mit Status, Fortschritt, Terminen und Meilensteinen.

| Punkt | Status |
|---|---|
| `GET /api/portal/projects`, `GET /api/portal/projects/{id}` über `modules/projekte/public/` | ✅ |
| Startseite: „Projekte“ über den Anliegen (nur wenn es welche gibt), mit Fortschritt | ✅ |
| Projektseite `/kundenportal/projekt/<id>`: Status, Fortschritt, Beginn, fertig bis, Beschreibung, Meilensteine | ✅ |

✅ **Erledigt** (19.10.2026): `depends_on` um `projekte` erweitert. Ein fremdes oder nicht
freigegebenes Projekt ergibt 404. Test: `backend/test_portal.py` (nur freigegebene Projekte der
eigenen Organisation, keine Aufgaben- oder Teamnamen in der Antwort).

## Erledigt und Stornieren

✅ **Erledigt** (19.10.2026).

- **Neu:** Auf einem offenen Anliegen kann der Kunde **„Erledigt“** wählen oder es **stornieren** (mit Rückfrage); das Team bekommt eine Mail.

`POST /api/portal/tickets/{id}/resolve` und `…/cancel` über `resolve_customer_ticket` und
`cancel_customer_ticket` in `modules/tickets/public/`. Stornieren schreibt den neuen Eintrag
`cancelled` in den Verlauf (der Kunde sieht „Von Ihnen storniert“) und setzt das Anliegen auf
erledigt; ein erledigtes lässt sich nicht mehr stornieren. Mit der Erweiterung
[Nextcloud Deck](../../../tickets/roadmap/v0-3/index.md#nextcloud-deck-als-quelle) geht die Karte
nach „Erledigt“, beim Stornieren bekommt sie zusätzlich das Label „Storniert“ — wie bisher im
Workflow „Ticket verwalten“ aus n8n.

