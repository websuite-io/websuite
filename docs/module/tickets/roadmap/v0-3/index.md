# Ticket 0.3 — Nextcloud Talk, Nextcloud Deck, WhatsApp

**Status:** 🚧 in Arbeit — Nextcloud Deck ✅ (19.10.2026), Frappe Helpdesk ✅ (20.10.2026), Talk geplant ([Plan](talk.md)), WhatsApp offen. Braucht den HTTP-Client aus [Core 0.8](../../../../roadmap/v0-8/index.md#ausgehender-http-client)
(✅), eine HTTPS-Adresse für eingehende Webhooks ([Core 1.1](../../../../roadmap/v1-1/index.md))
und das Abschalten von Erweiterungen ([Core 1.2](../../../../roadmap/v1-2/index.md#module-und-erweiterungen-abschalten)).

## Neu in dieser Version

- **Neu:** **Tickets aus Deck:** Tickets aus **Nextcloud Deck**: Karten mit dem Label eines Kunden erscheinen in seinem Kunden-Portal, samt Kommentaren; neue Tickets und Antworten aus dem Portal landen als Karte und Kommentar in Deck.
- **Neu:** **Einstellungen für Tickets:** Seite „Einstellungen“ in den Tickets – dort wird Deck eingerichtet: Board, Spalten, Labels der Kunden.
- **Neu:** **Tickets mit Frappe Helpdesk:** Ihr Team arbeitet im Helpdesk, Ihre Kunden sehen ihre Tickets und alle Antworten im Kunden-Portal. Neue Tickets und Antworten aus dem Portal stehen sofort im Helpdesk.
- **Neu:** **Im Helpdesk öffnen:** Knopf „Im Helpdesk öffnen“ am Ticket und über der Ticketliste.
- **Neu:** **Deck und Helpdesk je Unternehmen:** Bei mehreren Unternehmen bekommt jedes sein eigenes Deck-Board bzw. seinen eigenen Helpdesk – oben in den Einstellungen wählen Sie das Unternehmen, ein Punkt zeigt, ob es eingerichtet ist.
- **Neu:** **Automationen bei Tickets:** Neue Tickets, Kommentare, Statuswechsel und erledigte Tickets können Automationen auslösen, etwa in n8n.

Jede Integration ist eine **Erweiterung** unter `modules/tickets/extensions/<name>/` (Name mit `_`, nicht `-`: er ist Teil des Importpfads) mit eigener
`extension.json` und Version; sie importiert aus dem Core und aus `modules/tickets/public/`.

| Erweiterung | Punkte | Status |
|---|---|---|
| `nextcloud_talk` | Chat je Ticket in der WebSuite, synchron mit Nextcloud Talk; jede Person mit eigenem Konto, der Kunde im Portal — [Plan](talk.md) | ○ |
| `nextcloud_deck` | **Deck ist die Quelle** — siehe [unten](#nextcloud-deck-als-quelle) | ✅ 0.1.0 |
| `helpdesk` | **Frappe Helpdesk ist die Quelle** — siehe [unten](#frappe-helpdesk-als-quelle) | ✅ 0.1.0 (Beta) |
| `whatsapp` | Webhook für eingehende Nachrichten → Ticket am Kontakt (Telefonnummer nach der [Telefonregel](../../../crm/telefonnummern.md)); Antwort aus dem Ticket | ○ |

**Ereignisse für [Automationen](../../../automationen/index.md)** ([Core 1.3](../../../../roadmap/v1-3/ereignisse.md)):
`tickets.ticket.created`, `tickets.ticket.commented`, `tickets.ticket.status_changed`,
`tickets.ticket.closed`, aus dem Verlauf (`backend/webhook_events.py`) — ✅ (21.10.2026).

**Offen:** Welche Nextcloud (eigene Instanz je Kunde?), und welcher WhatsApp-Weg – siehe
[Ticket](../../index.md#offen).

## Nextcloud Deck als Quelle

**Entschieden am 19.10.2026** (bisher läuft das Ticketsystem über n8n mit Deck):

- **Deck ist die Quelle.** Das Team arbeitet in Deck weiter. Die WebSuite holt die Karten
  regelmässig und beim Öffnen des Portals, speichert eine Kopie als Tickets und zeigt daraus
  Kunden-Portal, Tickets-Liste und die Tickets an der Organisation im CRM.
- **Ein Board, Spalten = Status, ein Label je Kunde.** Je Spalte wird ein Status zugeordnet
  (offen, in Arbeit, wartet, erledigt), je Label eine Organisation aus dem CRM. Archivierte
  Karten gelten als erledigt.
- **Der Kunde sieht die Kommentare der Karte** und antwortet; seine Antwort wird ein Kommentar
  in Deck (mit seinem Namen davor). **Jeder Kommentar in Deck ist damit für den Kunden sichtbar**
  — interne Absprachen nicht in die Kommentare der Karte. Interne Notizen aus der WebSuite gehen
  nicht nach Deck.
- **Anmeldung bei Nextcloud** mit einem App-Passwort, als Verbindung des Core (Art `nextcloud`).
  Der Browser des Kunden spricht nie mit Nextcloud; das Backend filtert nach seiner Organisation.

| Punkt | Status |
|---|---|
| Ticket-Modul: Herkunft an Ticket und Verlauf (`external_source`, `external_id`), Funktionen in `public/` zum Einspielen | ✅ |
| Erweiterung `tickets.nextcloud_deck`: Verbindungsart `nextcloud`, Einstellungen (Board, Spalte → Status, Label → Organisation mit Vorschlag nach Namen) | ✅ |
| Abgleich Deck → WebSuite: Karten, Status, Kommentare; alle paar Minuten (Zeitpläne) und beim Öffnen des Portals | ✅ |
| WebSuite → Deck: neues Ticket im Portal → Karte mit Label in der Eingangsspalte; Antworten → Kommentare (je höchstens 1000 Zeichen, längere geteilt); Statuswechsel in der WebSuite → Karte in die Spalte; mit Warteschlange, falls Deck nicht erreichbar ist | ✅ |
| Seite „Einstellungen“ der Tickets mit Platz `tickets.settings` für Erweiterungen | ✅ |

Geprüft gegen die Doku der Deck-API (`docs/API.md` im Repository von Deck): REST unter
`/index.php/apps/deck/api/v1.0` (Boards mit Labels, Spalten mit Karten, Karte anlegen,
`assignLabel`, `reorder`), Kommentare über OCS unter `/ocs/v2.php/apps/deck/api/v1.0/cards/{id}/comments`.
Webhooks braucht es nicht — abgeholt wird; damit hängt dieser Teil nicht an Core 1.1.

### Angepasst an den bisherigen Ablauf mit n8n

Grundlage: die Beschreibung eines bestehenden n8n-Ablaufs (ein Deck-Board mit den Spalten
„Geplant/Aufgaben“ und „Fertig“).

| In n8n | Hier |
|---|---|
| Nur Karten mit dem Label **„Kundenfeedback“** sind Kundentickets; neue Karten bekommen es | Einstellung „Label für Kundentickets“ — ohne es wird die Karte nicht gespiegelt; neue Karten bekommen es |
| Kunden-Label = **Slug** aus NocoDB (`Organisations-URL`, z. B. `beispiel-gmbh-10012`), fehlt es: anlegen | Gleich: Name aus dem Feld `Organisations-URL` an den Leads der Organisation (einstellbar), sonst ihr Name; ein vorhandenes Label wird beim Abgleich der Organisation mit diesem Slug zugeordnet |
| Label **„Storniert“** statt Löschen | Einstellung „Label für storniert“ — solche Karten gelten als erledigt; „Stornieren“ im Portal setzt das Label |
| Feedback des Kunden als Kommentar „Kundenfeedback: …“, Karte zurück nach „Geplant“ | Antwort im Portal → Kommentar „Kundenfeedback (Name): …“; die Antwort öffnet das Ticket wieder, die Karte geht in die Spalte „Offen“. Alte Kommentare „Kundenfeedback: …“ werden als Kundenantwort erkannt |
| „Erledigt markieren“ → Karte nach „Fertig“ | Knopf „Erledigt“ im Portal ([Kunden-Portal 0.3.1](../../../kunden-portal/roadmap/v0-3/index.md#erledigt-und-stornieren)); jeder Statuswechsel in der WebSuite verschiebt die Karte |
| Karte verschwunden → Status „Geloescht“ | Ticket wird erledigt |
| Kunde über Link mit Slug | Kunde über ein [Portal-Konto](../../../../backend/portal-konten.md) seiner Organisation |

**Noch nicht übernommen** (aus dem n8n-Ablauf):

- **Anhänge** (WebDAV nach `/Deck/Tickets/`, mit der Karte geteilt) — beim neuen Ticket und beim Feedback.
- **Projekt** in der Deck-Karte — die Zuordnung selbst gibt es seit [Projekt 0.3](../../../projekte/roadmap/v0-3/index.md), auch beim neuen Anliegen im Portal.
- **Mail an support@** und **Matrix-Nachricht** beim Eingang (die WebSuite schickt bisher Mails an Zugeteilte/Admins, mit SMTP).
- Die **NocoDB-Tabelle der Tickets** (mit `DeckCardId`) wird nicht mehr gebraucht, wenn die WebSuite übernimmt. Bis dahin können beide nebeneinander laufen: der Abgleich der WebSuite liest das Board unabhängig von n8n. Der Workflow „Deck-Status abgleichen“ legt aber für jede neue Karte aus dem Portal ein knappes NocoDB-Ticket an, und schreibt ein Kunde über beide Wege, entstehen zwei Karten. Beim Umstieg also die Formular-Links aus n8n durch das Portal ersetzen und die vier Workflows abschalten.

✅ **Erledigt** (19.10.2026): Erweiterung `modules/tickets/extensions/nextcloud_deck/` (0.1.0):
`deck.py` (Client), `sync.py` (Abgleich, Warteschlange `Outbox`, `CardRef` für die Spalte),
`hooks.py` (Verlauf → Deck, Kunde öffnet Portal → Abgleich höchstens je Minute), `api.py`
(Einstellungen), Oberfläche `DeckSettings.svelte` auf der neuen Seite „Einstellungen“ der Tickets.
Ticket-Modul 0.3: Herkunftsfelder, `sources.importing`, Funktionen in `public/`. Zeitpläne des
Core räumen Verbindungen nur außerhalb einer Transaktion auf. Tests gegen ein nachgebautes Deck
(`backend/test_deck.py`); gegen ein echtes Nextcloud noch nicht geprüft.

## Frappe Helpdesk als Quelle

**Gewünscht am 20.10.2026:** schnell ein Ticketsystem mit Kunden-Portal, dessen Backend schon alles
kann — SLA, Zuweisung, Teams, Vorlagen, Aktivitäten. Frappe Helpdesk ist dieses Backend, die WebSuite
die Oberfläche für Kunden. Gehört zum Plan [Frappe](../../../frappe/index.md): installiert wird der Helpdesk mit dem Image
`modulstack-frappe` über Libre Workspace; die Verbindungsart `frappe` teilt er sich mit Frappe CRM
([CRM 0.6](../../../crm/roadmap/v0-6/index.md)).

- **Der Helpdesk ist die Quelle.** Das Team arbeitet im Helpdesk. Die WebSuite holt alle paar
  Minuten und beim Öffnen des Portals die Tickets, die seit dem letzten Mal geändert wurden
  (`modified`), und zeigt daraus Kunden-Portal, Tickets-Liste und Tickets an der Organisation.
- **Kunde = Organisation.** Je Kunde im Helpdesk (*HD Customer*) eine Organisation; gleiche Namen
  werden von selbst zugeordnet. Kunden ohne Organisation bleiben nur im Helpdesk. Eine Organisation
  ohne Kunden bekommt ihn mit ihrem ersten Ticket.
- **Der Kunde sieht, was Kunde und Team einander schreiben** (*Communication*). Interne Notizen
  im Helpdesk (*Comment*) und in der WebSuite bleiben, wo sie geschrieben wurden.
- **Aus dem Portal:** ein neues Ticket wird ein *HD Ticket* mit dem Kunden als Absender (der
  Kontakt wird angelegt), eine Antwort eine Nachricht vom Kunden, die das Ticket wieder öffnet.
- **Status** nach der Kategorie des Status im Helpdesk: Open → offen (in Arbeit bleibt), Paused →
  wartet, Resolved → erledigt. Zurück: wartet → Replied, erledigt → Resolved, storniert → Closed.
- **Anmeldung** mit API-Schlüssel und Geheimnis eines Agenten, als Verbindung des Core (Art
  `frappe`, mit Adresse für den Browser, wenn sie anders ist).

| Punkt | Status |
|---|---|
| Erweiterung `tickets.helpdesk`: Verbindungsart `frappe`, Einstellungen (Kunde → Organisation mit Vorschlag nach Namen, Abstand) | ✅ |
| Abgleich Helpdesk → WebSuite: nur geänderte Tickets, Status, Antworten, in der Zeitzone der Site | ✅ |
| WebSuite → Helpdesk: Ticket, Antworten, Status, Stornieren; mit Warteschlange, falls der Helpdesk nicht erreichbar ist | ✅ |
| Knopf „Im Helpdesk öffnen“ am Ticket (`tickets.ticket`) und über der Liste (neuer Platz `tickets.list.actions`) | ✅ |
| Wer den Knopf sieht, nach dem Recht „Helpdesk öffnen“ ([Rechte der Module](../../../../roadmap/v1-3/index.md#rechte-der-module)) | ○ |
| „Angelegt“ mit der Zeit aus dem Helpdesk statt der Zeit des ersten Abgleichs | ○ |
| Sofort statt alle paar Minuten: Webhook des Helpdesk auf die WebSuite ([Webhooks für Module](../../../../roadmap/v1-3/index.md#webhooks-für-module)) | ○ |
| Anhänge aus dem Portal und aus dem Helpdesk | ○ |

✅ **Erledigt** (20.10.2026): Erweiterung `modules/tickets/extensions/helpdesk/` (0.1.0, Beta):
`helpdesk.py` (REST von Frappe), `sync.py` (holen, Warteschlange), `hooks.py`, `api.py`
(`/api/tickets/helpdesk/settings`, `…/customers`, `…/sync`, `…/link`); Oberfläche
`HelpdeskSettings`, `OpenInHelpdesk`. Geprüft gegen Helpdesk 1.31 auf Frappe 15 (lokal in
Docker): Kunde, Kontakt, Ticket anlegen, Antwort von Kunde und Agent, Status. Tests gegen einen
nachgebauten Helpdesk mit denselben Antworten (`backend/test_helpdesk.py`).

**Sicherheits-Review vom 27.10.2026** — erledigt: die Einstellungen von Deck und Helpdesk sind nur
mit Sitzung erreichbar (nie mit API-Schlüssel); die Verbindung muss von der passenden Art sein, ein
Wechsel verlangt eine frische Anmeldung; unpassende Zahlen ergeben 400. Fehlermeldungen des
Helpdesk ohne interne Einzelheiten. Titel von Tickets ohne Steuerzeichen (Modul).

**Damit Antworten aus dem Helpdesk ohne E-Mail-Konto gehen**, steht in den Einstellungen des
Helpdesk „Skip Email Workflow“ an; der Kunde liest die Antworten im Portal. Sollen sie auch per
Mail hinausgehen, braucht der Helpdesk ein ausgehendes E-Mail-Konto.

## Anhänge in den Kundenordner (Deck 0.2)

**Status:** 🚧 gebaut am 26.10.2026, auf einer echten Nextcloud zu prüfen. Gewünscht am 26.10.2026:
Legt ein Kunde im Portal ein Anliegen mit einem Bild an, soll die Datei an der Deck-Karte hängen
und im Nextcloud-Ordner des Kunden im Unterordner **Inbox** landen. Den Ordner hinterlegt man im
CRM an der Organisation ([CRM 0.7](../../../crm/roadmap/v0-7/index.md#nextcloud-ordner-an-der-organisation)).

| Punkt | Aufwand | Status |
|---|---|---|
| Anhänge öffentlicher Einträge (neues Anliegen, Antwort an den Kunden oder vom Kunden) per WebDAV nach `<Kundenordner>/Inbox/` — `<Ticketnummer> <Name>`, nie überschreiben (`If-None-Match: *`, sonst „(2)“), fehlende Ordner anlegen; höchstens 20 MB | 1 Tag | ✅ |
| Dieselbe Datei an der Deck-Karte (REST v1.1, `type=file`); lehnt Deck ab, ein Kommentar mit Link auf die Datei (`index.php/f/<id>`) — er kommt beim Abgleich nicht zurück ins Portal | ½ Tag | ✅ |
| Ohne Kundenordner nur an die Karte; eigene Aufgabe `tickets.nextcloud_deck.attachments` jede Minute, Warteschlange mit Wiederholung, nie im Request des Kunden; interne Notizen und Eingespieltes gehen nie hinaus | ½ Tag | ✅ |
| Name des Unterordners in den Einstellungen von Deck (Vorgabe „Inbox“, leer = direkt in den Kundenordner) | Stunden | ✅ |
| Prüfprogramm `manage.py nextcloud_probe --connection … --board … [--ordner …]` gegen eine echte Nextcloud: Anmeldung, Deck, Karte, Kommentar, Inbox, Kartenanhang, Kalender, Kartenlink; räumt auf; „bereit für den Echtbetrieb: ja/nein“ | ½ Tag | ✅ |

**Auf einer echten Nextcloud prüfen:** Kartenanhang mit v1.1 (Deck legt die Datei zusätzlich im
Ordner „Deck“ ab — dann liegt sie zweimal; Alternative: die hochgeladene Datei mit der Karte teilen,
OCS-Share Typ 12); 412 bei vorhandener Datei; Kopf `OC-FileId`; Uploads bis 20 MB durch PHP und
Proxy; PROPFIND mit App-Passwort.

## Je Unternehmen (Core 1.3.5, Stufe 6)

✅ Erledigt: 27.10.2026

Aus „mehrere Deck-Boards / Helpdesk-Verbindungen je Unternehmen“ der
[Core-Roadmap 1.3.5](../../../../roadmap/v1-3-5/index.md). Bis Stufe 3 gab es eine Konfiguration mit
der Einstellung „Unternehmen“; jetzt hat **jedes Unternehmen seine eigene** – mit einem Unternehmen
ändert sich nichts.

| Punkt | Status |
|---|---|
| `DeckSettings` und `HelpdeskSettings` je Unternehmen (`company` Pflicht und eindeutig); Labels, Kunden, Karten und Warteschlange gehören ihrer Konfiguration, eindeutig je Konfiguration (Label, Karte, Kunde). Migration: die vorhandene Zeile bekommt bei leerem Unternehmen das erste, alles Übrige gehört ihr | ✅ |
| Abgleich: die Zeitpläne `tickets.nextcloud_deck.sync`, `…attachments` und `tickets.helpdesk.sync` laufen über alle eingerichteten Konfigurationen; der Abstand ist der kleinste von ihnen. Scheitert eine, laufen die anderen weiter, jede merkt sich ihren eigenen Fehler | ✅ |
| Hinüber: ein Ticket geht nur an die Konfiguration seines Unternehmens; die Warteschlange trägt ihre Konfiguration. „Vom Board verschwunden → erledigt“ nur für Tickets dieser Konfiguration | ✅ |
| `tickets/public`: `external_tickets(source, company_id=…, prefix=…)`; `upsert_external_ticket` ändert nie ein Ticket eines anderen Unternehmens (`skipped`, im Bericht gezählt) | ✅ |
| API: `company_id` (Abfrage oder Rumpf) wählt die Konfiguration, ohne: das gewählte Unternehmen, unter „Alle“ das erste sichtbare; fremde 404. `GET /settings` liefert `companies` (Stand je sichtbarem Unternehmen), `POST /sync?company_id=` gleicht eines ab, ohne alle sichtbaren. Eine neue oder andere Verbindung – auch die erste eines Unternehmens – nur frisch angemeldet | ✅ |
| `/api/tickets/helpdesk/link` nimmt den Helpdesk des Unternehmens des Tickets und antwortet nur zu Tickets, die das Konto sieht | ✅ |
| Oberfläche: Umschalter der Unternehmen oben in den Einstellungen von Deck und Helpdesk, Stand als Punkt mit Tooltip; die Auswahl „Unternehmen“ entfällt | ✅ |

**Kennung am Ticket.** `Ticket(external_source, external_id)` ist überall eindeutig, Kartennummern
und Namen der *HD Ticket* aber nur in *einer* Nextcloud bzw. *einem* Helpdesk – zwei Unternehmen mit
eigener Instanz haben beide eine Karte 100. Darum: die **erste Konfiguration** (`pk=1`, die von vor
Stufe 6) schreibt die Nummer **wie bisher** (`"100"`) – vorhandene Tickets, Verweise und Links
bleiben gültig, ohne Umschreiben. **Jede weitere** schreibt ihre Kennung davor (`"2:100"`). Beide
Systeme vergeben nur Ziffern, ein „:“ kommt in ihren Nummern nicht vor; so kann keine Kennung einer
anderen Konfiguration gleichen. Damit das auch auf PostgreSQL hält (die erste Zeile legte früher
`load()` mit `pk=1` an, ohne die Folge weiterzuzählen), vergibt das Modell neue Kennungen selbst
(höchste + 1).

**Fremde Tickets bleiben unberührt.** Gehörte die eine Konfiguration nach Stufe 3 einem anderen
Unternehmen als heute, liegen ihre Tickets dort; der Abgleich überspringt sie (Bericht `skipped`)
statt sie zu ändern oder zu verschieben.

**Nummern mit Kurzzeichen:** der Zusatz „— OM-T3 aus der WebSuite“ im Helpdesk wird beim Einspielen
auch mit dem Kurzzeichen des Unternehmens vorn erkannt und weggelassen.
