# Ticket 0.6 — Support im Team

**Status:** ✅ fertig (Beta) seit 28.10.2026 — aus [1.0](../v1-0/index.md) vorgezogen: Textbausteine,
Kategorien und Warteschlangen, Geschäftszeiten in den Fristen, Zusammenführen, Benachrichtigungen.
Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Meldungen an Konten, Hilfe-Verweis) und
[1.3.5, Stufe 6](../../../../roadmap/v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen)
(Einstellungen je Unternehmen); den Mail-Eingang bringt [Mail 0.1](../../../mail/roadmap/v0-1/index.md)
(`tickets.mail`).

## Neu in dieser Version

- **Neu:** **Textbausteine:** Vorlagen für Antworten mit Platzhaltern wie {vorname} oder {nummer} – für alle oder je Unternehmen. Im Antwortfeld fügt das Symbol oder „/kürzel“ sie mit den Werten des Tickets ein.
- **Neu:** **Kategorien und Warteschlangen:** Tickets bekommen eine Kategorie und eine Warteschlange (eine Gruppe). Je Kategorie legen Sie fest, in welche Warteschlange und an wen ein neues Ticket kommt; ein Postfach gibt die Kategorie seiner Mails vor.
- **Neu:** **Meine Tickets:** In der Seitenleiste „Mir zugeteilt“, „Meine Gruppe“ und „Nicht zugeteilt“ – jeweils nur, was noch zu tun ist.
- **Neu:** **Geschäftszeiten:** Fristen zählen auf Wunsch nur an Arbeitstagen zwischen Beginn und Ende, ohne Ihre Feiertage. Ampel und Erinnerungen rechnen damit.
- **Neu:** **Zusammenführen:** Ein doppeltes Ticket geht mit Verlauf, Anhängen und Mails in ein anderes; die alte Nummer führt weiter, eine Antwort in der alten Mail landet im richtigen Ticket.
- **Neu:** **Benachrichtigungen:** Die Glocke meldet, wenn Ihnen ein Ticket zugeteilt wird, der Kunde antwortet oder eine Frist bald fällig ist – jede Art schalten Sie unter „Benachrichtigungen“ in der Liste ab.
- **Neu:** **Hilfe:** Das „?“ oben führt zu „So geht’s“ für Tickets.
- **Geändert:** **Zuständig nur aus dem Team:** Zuteilen lässt sich nur, wer zum Team des Unternehmens gehört – nie ein Kunde.
- **Geändert:** **Tickets aus einer Mail:** Im Verlauf steht der Absender statt „Jemand“.

### Backend

- **Neu:** **Für Programme:** Spalten `category`, `queue`, `response_due_at`, `resolve_due_at` in `tickets_tickets`, `merged_from` im Verlauf; Signale `ticket_merged` und `ticket_merge_check` sowie `merged_into` in `public/` für Erweiterungen.
- **Geändert:** **Zusammenführen nur in der App:** nur mit Sitzung und frischer Anmeldung, nie mit API-Schlüssel oder MCP, nicht in der Demo.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **Textbausteine** je Unternehmen oder für alle (`TicketTemplates`, `CompanySettings`): Name, Kürzel, Text; Platzhalter `{name}` per Regex in einem Durchgang am Server ersetzt (`templates.py`), unbekannte bleiben; im Antwortfeld Symbol oder „/kürzel“ (`TemplatePicker`) | 1 Tag | ✅ |
| **Kategorien und Warteschlangen** (`TicketRouting`, `routing.py`): Kategorie und Gruppe am Ticket, Regel je Kategorie (Warteschlange, Zuständiger), Kategorie je Postfach in `tickets.mail`; Ansichten in der Seitenleiste, Filter und Spalten in der Liste | 1½ Tage | ✅ |
| **Geschäftszeiten in den Fristen** (`TicketSla.hours`, `sla.add_business_minutes`): Arbeitstage, Beginn, Ende, Feiertage als Liste, Zeitzone Europe/Berlin; fällig am Ticket gespeichert, nach dem Ändern neu gerechnet | 1 Tag | ✅ |
| **Zusammenführen** (`merge.py`, `/api/tickets/merge`): Vorschau, Verlauf, Anhänge, Mails und Empfänger ziehen mit, `TicketAlias` für alte Kennung, Nummer und Herkunft | 1½ Tage | ✅ |
| **Benachrichtigungen** (`notify.py`): zugeteilt, Antwort des Kunden (ohne Zuständigen an die Gruppe), Frist bald fällig (einmal je Frist); je Konto abschaltbar (`TicketNotifySettings`) | 1 Tag | ✅ |
| **Hilfe** `docs/module/tickets/hilfe.md`, „?“ über `help` in `register()` | ½ Tag | ✅ |
| **Sicherheits-Review** der neuen Wege | ½ Tag | ✅ |

Erledigt: 28.10.2026. Migrationen `tickets.0012_support_im_team`, `tickets_mail.0004_kategorie`.
Tests: `test_team.py` (Geschäftszeiten über Wochenende, Feiertage und Zeitumstellung mit festen
Zeiten, Textbausteine, Regeln, Benachrichtigungen, Portal ohne interne Felder), `test_merge.py`,
`tickets.mail`: Mails ziehen beim Zusammenführen mit, Kategorie je Postfach; Vitest für Ampel mit
Geschäftszeiten, Textbausteine, Ansichten, Kategorie-Schlüssel.

## Entscheidungen

- **Warteschlange = Gruppe.** Kein eigenes Team-Modell: die Gruppen aus Einstellungen → Gruppen.
  Reihum zuteilen kommt später, wenn ein Kunde es braucht.
- **Textbausteine je Unternehmen, nicht persönlich.** Eine eigene Zeile eines Unternehmens gilt ganz
  (wie die Fristen); persönliche Bausteine folgen bei Bedarf.
- **Fällig steht am Ticket.** Die Rechnung mit Geschäftszeiten läuft einmal am Server; die Liste liest
  das Ergebnis, statt Zeitzonen im Browser nachzurechnen.
- **Zusammenführen löscht die Quelle** und hält ihre Kennung, Nummer und Herkunft fest (`TicketAlias`)
  – wie im CRM. Zwei verschiedene Organisationen gehen nie zusammen; fehlt einem Ticket die
  Organisation, bestätigt man eigens, dass danach andere Kunden den Verlauf lesen. Tickets aus Deck,
  Helpdesk oder NocoDB führt man dort zusammen.
- **Zufriedenheit** (`tickets.zufriedenheit`) bleibt für 1.0 offen.

## Sicherheits-Review vom 28.10.2026

✅ Kurzes Review der neuen Wege (Zusammenführen besonders), nach den Lehren aus dem CRM-Review. Behoben,
je mit Test (`test_merge.py`, `tickets.helpdesk`):

- **Öffentliche Adresse eines Formulars** nennt nach dem Zusammenführen nur die alte Nummer, nie die
  des Ziels.
- **Nichts geht still verloren:** Zusatzfelder der Quelle verlangen eine eigene Bestätigung
  (`confirm_loss`).
- **Helpdesk:** ein Ticket, dessen Ausgang zum Helpdesk noch wartet, hält an.
- **Alte Nummer** führt nur zu einem Ziel, das das Konto sieht.

Geprüft und in Ordnung: beide Tickets sichtbar und schreibbar, Organisationen im CRM sichtbar, gleiches
Unternehmen, `select_for_update` und 409, Bremse, nur Sitzung (`SESSION_ONLY`), frisch angemeldet,
Demo zu, kein MCP; Portal sieht weder Kategorie, Warteschlange, Textbausteine noch interne Notizen
oder den Eintrag „zusammengeführt“; Zuständige nur aus dem Team (Speichern, Regeln, Sicherung);
Textbausteine und Einstellungen nur im eigenen Unternehmen, ändern nur Administratoren.

✅ Nach dem Ändern der Fristen rechnet `refresh_due` alle offenen Tickets in der Anfrage neu –
bei sehr vielen Tickets in den Zeitplan verlegen (Leistung, [1.0](../v1-0/index.md)).
Erledigt: 30.10.2026 in [1.0](../v1-0/index.md) - über 500 offene Tickets rechnet der Zeitplan `tickets.sla.refresh`.
