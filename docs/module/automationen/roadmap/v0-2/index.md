# Automationen 0.2 — Updates, Läufe, Tickets

**Status:** ✅ fertig (21.10.2026): gegen ein nachgebautes und gegen ein echtes n8n 2.44
geprüft. Braucht [Core 1.3](../../../../roadmap/v1-3/ereignisse.md),
[Automationen 0.1](../v0-1/index.md) und [Ticket 0.3](../../../tickets/roadmap/v0-3/index.md)
(Ereignisse der Tickets).

## Neu in dieser Version

- **Neu:** **Läufe sehen:** Zu jeder Automation die letzten Läufe aus n8n, mit Link zum Lauf dort. Ist der letzte gescheitert, wird der Punkt rot.
- **Neu:** **Vorlagen aktualisieren:** Gibt es eine neue Fassung einer Vorlage, erscheint ein Knopf. Wurde die Automation in n8n nicht verändert, wird sie ersetzt – der Mail-Zugang bleibt. Wurde sie verändert, kommt die neue Fassung daneben und die alte bleibt ausgeschaltet als „alte Fassung“ stehen.
- **Neu:** **Vorlagen für Tickets:** zwei Vorlagen für Tickets: das Team bei jedem neuen Ticket benachrichtigen, und werktags an Tickets erinnern, die seit zwei Tagen niemand angefasst hat.

| Punkt | Aufwand | Status |
|---|---|---|
| `Provider`: `runs`, `fingerprint`, `replace`, `copy` — das Modul kennt weiter kein Programm | Stunden | ✅ |
| Update einer Vorlage: unverändert in n8n (Prüfsumme gleich) → ersetzen, dieselbe Kennung und derselbe Webhook; verändert → neue Fassung daneben, die alte ausgeschaltet und als „(alte Fassung)“ benannt | 1 Tag | ✅ |
| Zugänge (SMTP …) zählen nicht als Änderung und werden in die neue Fassung übernommen | Stunden | ✅ |
| Läufe je Automation aus n8n (`GET /api/v1/executions`): letzter Lauf im Punkt, Dialog „Läufe“ mit Link nach n8n | 1 Tag | ✅ |
| Vorlagen für Tickets: neues Ticket → Mail ans Team; Ticket zwei Tage ohne Antwort → Mail ans Team (werktags 9 Uhr) | ½ Tag | ✅ |

**Fertig, wenn** ein Update eine in n8n geänderte Automation stehen lässt und daneben die neue
Version anbietet.

✅ **Erledigt** (21.10.2026): `backend/api.py` (`/installed/{id}/update`, `/runs`,
`/installed/{id}/runs`), n8n `provider.py` (`checksum` ohne Lage und Zugänge, `replace`, `copy`,
`runs`), `client.py` (`workflow`, `update_workflow`, `executions`); Oberfläche: Knopf
„Aktualisieren“, `RunsDialog`. Vorlagen unter `vorlagen/tickets/`. Gegen n8n 2.44.5 geprüft:
Mail-Zugang eingetragen, eingeschaltet, Lauf gelesen; Update ersetzt an Ort und Stelle (Zugang
übernommen, Mail mit neuem Betreff angekommen); nach einer Änderung in n8n neue Fassung daneben,
alte ausgeschaltet und umbenannt, neue Mail angekommen. Die Abfrage der Ticket-Vorlage „ohne
Antwort“ ist in n8n eingespielt, aber noch nicht im Lauf geprüft (gleiche Form wie die geprüfte
Abfrage der Leads).
