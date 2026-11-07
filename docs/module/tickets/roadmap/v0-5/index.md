# Ticket 0.5 — Fristen, Formular und Live-Chat

**Status:** 🚧 in Arbeit. Gewünscht am 22.10.2026. Braucht Core 1.3.

| Punkt | Aufwand | Status |
|---|---|---|
| **Fristen (SLA):** erste Antwort und Lösung je Priorität, in den Einstellungen; Ampel in der Liste, Ereignis `tickets.ticket.sla_breached` (Automationen, KPI) | 2 Tage | ✅ |
| **Formular auf der Webseite:** Anfrage wird Ticket an der Organisation (über die E-Mail), wie die Leads der [Kampagnen](../../../kampagnen/index.md) — OpnForm-Webhook oder eigenes Formular im Plugin „WebSuite für WordPress“ | 1½ Tage | ✅ OpnForm und eigene Formulare |
| **Zähler in der Seitenleiste:** offene und mir zugeteilte Tickets als Zahl am Eintrag (`count` in `SideItem`, gibt es im Core) — wie im Dashboard von „Kaufsignale“ ([Core 1.3.2](../../../../roadmap/v1-3-2/index.md#kennzahlen-und-alle-anzeigen-in-widgets)); gezählt bei jedem Seitenwechsel (`countMineOpen`) | 2 Stunden | ✅ 25.10.2026 |
| **Nummern nach dem ID-Schema:** vorn Organisation oder (im Portal gewählt) Projekt, dahinter `T{n}` je davon (`parent`, `display_id`); fest beim Anlegen, auch wenn das Ticket später an ein Projekt kommt (entschieden 25.10.2026); bestehende behalten ihre Zahl (`O3305T2`, Migration `0008`); der Teil für Produkte (`P{id}`) kommt mit [Leistungen](../../../leistungen/roadmap/v0-4/index.md) | ½ Tag | ✅ 25.10.2026 |
| **Je Unternehmen** ([Core 1.3.5, Stufe 6](../../../../roadmap/v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen)): Fristen für alle oder je Unternehmen, Kurzzeichen vor neuen Nummern (`OM-O5T1`, `OM-T1`) mit eigenem Zähler | 1 Tag | ✅ 28.10.2026 |
| **Live-Chat** als Erweiterung `tickets.chat`: Fenster auf der Webseite, das Gespräch wird Ticket; Anbieter Nextcloud Talk (Gastzugang) oder Chatwoot | 3 Tage | ○ |

**Fertig, wenn** ein Ticket über einer Frist rot wird und eine Anfrage aus dem Formular der
Webseite als Ticket an der richtigen Organisation landet.

✅ **Erledigt** (22.10.2026): Fristen — `TicketSla` und die Zeiten am Ticket (Migration
`0006_fristen`), `backend/sla.py` (erste Reaktion aus dem Verlauf, Zeitplan `tickets.sla` alle
5 Minuten), `GET|PUT /api/tickets/sla`, Ampel `frontend/lib/sla.ts` mit `SlaDot` in Liste und
Ticket, Einstellungen unter Tickets → Einstellungen. Tests: `test_sla.py`, `sla.test.ts`.

✅ **Erledigt** (22.10.2026): Formulare der Webseite — `TicketForm` (Migration `0007_formulare`),
`backend/webforms.py` (Verwaltung für Admins, öffentliche Adresse `/api/tickets/hook/{token}`,
Zuordnung über die E-Mail im CRM, einmal je `submission_id`), Abschnitt unter Tickets →
Einstellungen. Felder und Signatur liest der Core (`core/backend/platform/webforms.py`), die
Kampagnen nutzen dieselbe Stelle. Tests: `test_webforms.py`. Offen: Live-Chat.

✅ **Erledigt** (28.10.2026): Je Unternehmen (Core 1.3.5, Stufe 6) — `TicketSla` nimmt den Baustein
`CompanySettings` des Core (Migration `0011_fristen_je_unternehmen`): die Zeile `pk=1` gilt für alle,
ein Unternehmen kann eigene Fristen haben, die dann ganz gelten. `GET /api/tickets/sla` liefert die
für alle und unter `companies` die eigenen der sichtbaren Unternehmen (die Ampel nimmt die des
Tickets); `GET /api/tickets/sla/settings?company_id=`, `PUT /api/tickets/sla` mit `company_id`,
`DELETE /api/tickets/sla?company_id=` (wieder die für alle). Nur Administratoren; die Fristen für alle
ändert nur, wer zu allen Unternehmen gehört; ein fremdes Unternehmen gibt es nicht (404). Der
Zeitplan prüft jedes Ticket gegen die Fristen seines Unternehmens. Oberfläche: „Für alle · Für …“
über den Fristen (ab zwei Unternehmen), „Werte für alle nehmen“. Nummern: hat ein Unternehmen
„Kurzzeichen vor die Nummer“ an, beginnen seine neuen Tickets ohne Projekt mit `OM-` und zählen je
Unternehmen, auch an einer Organisation der gemeinsamen Kartei. Tests: `test_stufe6.py`.

## Neu in dieser Version

- **Neu:** **Fristen je Unternehmen:** Ab zwei Unternehmen stellen Sie die Fristen für alle oder für ein einzelnes Unternehmen ein; jedes Ticket rechnet mit den Fristen seines Unternehmens.
- **Neu:** **Kurzzeichen vor der Nummer:** Hat ein Unternehmen „Kurzzeichen vor die Nummer“ eingeschaltet, heißen seine neuen Tickets etwa `OM-O13418T1` und zählen getrennt von denen anderer Unternehmen.
