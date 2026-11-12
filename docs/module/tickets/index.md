# Ticket

**Aktuelle Version:** v0.7.0 (Beta)

**Status:** ✅ in Betrieb · **Art:** App · **Code:** `modules/tickets/`

Anfragen und Aufgaben von Kunden festhalten und abarbeiten – jedes Ticket an einer
Organisation und einem Kontakt aus dem [CRM](../crm/index.md).

## Was dazugehört

- **Tickets** mit Nummer nach dem [ID-Schema](../crm/roadmap/funktionsliste.md#allgemeine-verlinkungen-und-id-regeln) (`O2051T4`, mit Projekt beim Anlegen `O2051PR1T1`; gezählt je Organisation bzw. Projekt, nie geändert), Titel, Beschreibung, Status (offen, in Arbeit, wartet,
  erledigt), Priorität (niedrig, normal, hoch) und zuständigem Konto. Alle Tickets gehören dem
  Team (`scope="shared"`), wie die Daten im CRM.
- **Bezug zum CRM** – ein Ticket hängt an einer Organisation (optional mit Kontakt), als
  Fremdschlüssel auf `crm.Organization`/`crm.Contact` (`depends_on: ["crm"]`). Wird die
  Organisation gelöscht, bleibt das Ticket ohne sie stehen.
- **Verlauf** – angelegt, Statuswechsel, Änderungen (`signals.py`) und Kommentare, wie die
  Chronik im CRM. Ein Eintrag wird nie geändert. Ein Kommentar ist eine interne Notiz oder
  eine **Antwort an den Kunden** (`public`); was Kunden im [Kunden-Portal](../kunden-portal/index.md)
  schreiben, ist immer öffentlich (`from_customer`).
- **Liste** unter `/tickets` mit Suche und Filtern (Status, Priorität, zugeteilt, angelegt),
  Detailseite unter `/tickets/ticket/<id>`.
- **Auf der Organisation** im CRM eine Karte „Tickets“ mit den offenen Tickets und einem Knopf
  zum Anlegen — ein Beitrag zum Platz `crm.organization`
  ([Beiträge zu Seiten anderer Module](../../roadmap/v1-3/index.md#beiträge-zu-seiten-anderer-module)).
- **Fristen** ([Ticket 0.5](roadmap/v0-5/index.md)) – je Priorität eine Frist für die erste Antwort
  und für die Lösung, unter Tickets → Einstellungen. Erste Antwort ist die erste Antwort an den
  Kunden oder der erste Wechsel weg von „Offen“; gerechnet ab dem Anlegen, durchgehend. In der
  Liste (Spalte „Frist“) und am Ticket ein Punkt: grün, gelb (letztes Viertel), rot (überfällig).
  Der Zeitplan `tickets.sla` meldet jede verstrichene Frist einmal als `tickets.ticket.sla_breached`.
  Nach dem Ändern der Fristen rechnet das Speichern die Fälligkeiten von bis zu 500 offenen Tickets
  gleich neu, bei mehr der Zeitplan `tickets.sla.refresh` in der nächsten Minute ([Ticket 1.0](roadmap/v1-0/index.md)).
- **Formulare der Webseite** ([Ticket 0.5](roadmap/v0-5/index.md)) – unter Tickets → Einstellungen
  ein Formular anlegen, seine Adresse in OpnForm (Integrationen → Webhook) oder als Ziel eines
  eigenen Formulars eintragen. Jede Einsendung wird ein Ticket mit der Priorität des Formulars:
  Betreff (sonst die erste Zeile der Nachricht) als Titel, Nachricht, Absender und übrige Felder
  in der Beschreibung. Die E-Mail eines Formulars kann jeder eintragen: gehört sie einem Kontakt
  oder einer Organisation im CRM, nennt die Beschreibung ihn, zugeordnet wird von Hand
  ([Ticket 1.0](roadmap/v1-0/index.md)). Die Antwort an das Formular nennt keine Nummer. Mit
  Geheimnis zählen nur signierte Einsendungen, ohne ist die Einsendung je Adresse gebremst;
  dieselbe `submission_id` wird nur einmal ein Ticket. Die Felder liest der Core
  (`core/backend/platform/webforms.py`, auch für die Kampagnen).
- **Support im Team** ([Ticket 0.6](roadmap/v0-6/index.md)) – **Textbausteine** mit Platzhaltern
  („/kürzel“ im Antwortfeld), **Kategorien und Warteschlangen** (Gruppen) mit Regel je Kategorie,
  Ansichten „Mir zugeteilt“, „Meine Gruppe“, „Nicht zugeteilt“; **Geschäftszeiten** in den Fristen
  (fällig steht am Ticket); **Zusammenführen** doppelter Tickets (alte Nummer führt weiter);
  **Benachrichtigungen** der Glocke, je Konto abschaltbar. Für Nutzer: [So geht’s](hilfe.md).
- **Aufteilen, Massenänderung, Zuteilen** ([Ticket 0.7](roadmap/v0-7/index.md)) – Kommentare mit Anhängen
  in ein neues Ticket **aufteilen** (Verweis in beiden); in der Liste **mehrere Tickets** auf einmal ändern
  oder erledigen; neue Tickets **reihum** je Warteschlange (ohne Abwesende) oder an den **Betreuer der
  Organisation**; **eigene Textbausteine** neben denen des Unternehmens; Bausteine und Mails in der
  **Sprache des Kontakts** (Feld „Sprache der Mails“ im CRM); Tickets in der **Suche** über alle Module.

## Tabellen und Schnittstellen

| Was | Wo |
|---|---|
| `tickets_tickets` | `/api/db`, gemeinsam; abgeleitet: `display_id`, `organization_name`, Kontaktname |
| `tickets_events` | `/api/db`, nur lesen |
| Kommentar schreiben | `POST /api/tickets/{id}/comments` (`{"body": "…", "public": false}`) |
| Formulare | `GET/POST /api/tickets/webforms/forms`, `PATCH/DELETE …/{id}`, `POST …/{id}/token` (Admins, nur mit Sitzung; Anlegen, Geheimnis, neue Adresse, Löschen frisch angemeldet); Einsendung `POST /api/tickets/hook/{token}` (öffentlich, Token, optional HMAC `X-Webhook-Signature`) |
| Fristen | `GET /api/tickets/sla` (Team), `PUT` nur Admins: `{"enabled": true, "targets": {"high": {"response": 60, "resolve": 480}}}` in Minuten; am Ticket `first_response_at`, `response_breached_at`, `resolve_breached_at` |
| Support im Team | `GET /api/tickets/routing` (Team), `GET /api/tickets/routing/settings`, `PUT/DELETE /api/tickets/routing` (Admins); `GET /api/tickets/{id}/templates`, `POST …/templates/{tid}/render`, `GET /api/tickets/templates/settings`, `PUT/DELETE /api/tickets/templates` (Admins); `GET/PUT /api/tickets/notifications` (eigenes Konto); `GET /api/tickets/resolve/{alt}` |
| Zusammenführen | `POST /api/tickets/merge/preview`, `POST /api/tickets/merge` (`confirm`, `confirm_portal`, `confirm_loss`) – nur Sitzung, frisch angemeldet |
| Aufteilen (0.7) | `POST /api/tickets/split/preview`, `POST /api/tickets/split` (`ticket_id`, `event_ids`, `title`) – nur Sitzung, gebremst |
| Eigene Textbausteine (0.7) | `GET/PUT /api/tickets/templates/mine` (eigenes Konto); Zuteilen in `assign` von `/api/tickets/routing`, Abwesend als `away` in `/api/tickets/notifications` |
| Für andere Module | `modules/tickets/public/`: Tickets einer Organisation für Kunden, ohne Internes |
| MCP | `tickets_list`, `tickets_get`, `tickets_create`, `tickets_update`, `tickets_comment` |
| Sicherung | beide Tabellen ganz; eingelesen wird nur, was fehlt |

## Erweiterungen

Integrationen sind nach dem [White Paper](../../index.md#erweiterungen) **Erweiterungen**
des Moduls – je ein Ordner unter `modules/tickets/extensions/`, eigene Version, je Kunde im
Produkt einschaltbar:

| Erweiterung | Was sie tut |
|---|---|
| **Nextcloud Talk** | je Ticket ein Gespräch in Nextcloud Talk; Hinweise bei neuen Tickets in einen Talk-Raum |
| **Nextcloud Deck** (`tickets.nextcloud_deck`, 0.2.0 Beta) | **Deck ist die Quelle**: Karten eines Boards mit dem Label eines Kunden werden seine Tickets, Spalten sind der Status, Kommentare der Verlauf; neue Tickets und Antworten aus dem Portal gehen als Karte und Kommentar nach Deck, ihre Anhänge an die Karte und in `<Kundenordner>/Inbox` ([Deck 0.2](roadmap/v0-3/index.md#anhänge-in-den-kundenordner-deck-02)). Einrichten unter Tickets → Einstellungen – [Ticket 0.3](roadmap/v0-3/index.md#nextcloud-deck-als-quelle) |
| **Frappe Helpdesk** (`tickets.helpdesk`, ✅ 0.1.0, Beta) | **Der Helpdesk ist die Quelle**: das Team arbeitet im Helpdesk (SLA, Zuweisung, Teams, Vorlagen), Tickets der Kunden, die einer Organisation zugeordnet sind, stehen in der WebSuite und im Kunden-Portal mit allen Antworten an den Kunden; neue Tickets und Antworten aus dem Portal gehen sofort in den Helpdesk. Knopf „Im Helpdesk öffnen“ am Ticket und über der Liste – [Ticket 0.3](roadmap/v0-3/index.md#frappe-helpdesk-als-quelle) |
| **KI-Vorschläge** (`tickets.ki`, 0.3.0 Beta, braucht die [KI](../ki/index.md)) | Knopf „Vorschlag der KI“ am Antwortfeld; mit „Antwortvorschläge automatisch“ (ab Werk aus, seit [0.7](roadmap/v0-7/index.md) je Unternehmen) ein Entwurf der KI bei jedem neuen Anliegen aus dem Portal, über dem Antwortfeld zum Übernehmen oder Verwerfen — an den Kunden geht nur, was das Team sendet – [KI 0.3](../ki/roadmap/v0-3/index.md) |
| **Zufriedenheit** (`tickets.zufriedenheit`, 0.1.0 Beta, braucht das [Kunden-Portal](../kunden-portal/index.md)) | Nach „erledigt“ eine Mail an den Kontakt mit Link zur Bewertung (1–5 Sterne und ein Satz, einmal, 30 Tage, ohne Anmeldung) und dieselbe Frage im Portal am Anliegen; die Bewertung steht am Ticket, Ereignis `tickets.rating.submitted` und Vorlage „Zufriedenheit mit Tickets“ in [KPI](../kpi/index.md) – [Ticket 0.7](roadmap/v0-7/index.md) |
| **WhatsApp** | eingehende WhatsApp-Nachrichten werden Tickets, Antworten gehen zurück |

Für Erweiterungen hat die Tickets-App eine Seite **Einstellungen** (`/tickets/einstellungen`, nur
Admins) mit dem Platz `tickets.settings`; am Ticket gibt es den Platz `tickets.ticket`, über der Liste
`tickets.list.actions`. Tickets und Verlaufseinträge merken sich ihre Herkunft
(`external_source`/`external_id`, `TicketEvent.source`); `modules/tickets/public/` bietet
Erweiterungen `upsert_external_ticket`, `add_external_comment`, `importing` und das Signal
`customer_tickets_requested` (ein Kunde öffnet seine Tickets).

## Offen

- WhatsApp: über die offizielle WhatsApp Business Cloud API (Meta, Firmenprüfung nötig) oder
  einen Anbieter dazwischen?

Was geplant ist: [Roadmap](roadmap/index.md).
