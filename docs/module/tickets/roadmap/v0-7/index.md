# Ticket 0.7 — Aufteilen, Massenänderung, Zuteilen, Zufriedenheit

**Status:** ✅ fertig (Beta) seit 29.10.2026 — aus [1.0](../v1-0/index.md) vorgezogen: Aufteilen,
Massenänderung, Zuteilen nach Organisation und reihum, eigene Textbausteine, Mails und Bausteine in der
Sprache des Kontakts, Entwürfe der KI je Unternehmen, Suche über alle Module und die Erweiterung
`tickets.zufriedenheit`. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Suche über alle
Module, Demo-Daten, Reife-Prüfung) und [CRM](../../../crm/index.md) mit Sprache am Kontakt (diese
Version bringt das Feld mit).

## Neu in dieser Version

- **Neu:** **Aufteilen:** Schreibt ein Kunde ein zweites Anliegen in ein Ticket, nehmen Sie die passenden Kommentare mit ihren Anhängen in ein neues Ticket – gleiche Organisation, gleicher Kontakt. In beiden Tickets führt ein Verweis zum anderen.
- **Neu:** **Mehrere Tickets auf einmal ändern:** In der Liste Tickets ankreuzen und für alle Status, Priorität, Zuständigen, Kategorie oder Warteschlange setzen – oder alle erledigen. Passt es für eines nicht, ändert sich keines.
- **Neu:** **Reihum zuteilen:** Je Warteschlange bekommt ein neues Ticket ohne Zuständigen, wer dort am längsten kein neues bekam. Wer „Abwesend“ einschaltet (Glocke in der Liste), bekommt so lange keine.
- **Neu:** **Betreuer der Organisation:** Auf Wunsch geht ein neues Ticket an den Betreuer seiner Organisation im CRM.
- **Neu:** **Eigene Textbausteine:** Neben denen des Unternehmens eigene Bausteine, die nur Sie sehen – im Antwortfeld unter „Eigene Textbausteine bearbeiten …“.
- **Neu:** **In der Sprache des Kunden:** Am Kontakt im CRM steht, ob er Deutsch oder Englisch liest. Textbausteine haben dazu einen englischen Text, und der kommt dann ins Antwortfeld; Mails an ihn gehen in seiner Sprache.
- **Neu:** **Zufriedenheit** (Erweiterung): Nach „erledigt“ bewertet der Kunde mit 1 bis 5 Sternen – im Portal oder über einen Link in der Mail. Die Bewertung steht am Ticket, der Schnitt je Woche in KPI.
- **Neu:** **Tickets in der Suche:** Die Suche oben findet Tickets nach Nummer, Betreff und Organisation – auch eine alte Nummer nach dem Zusammenführen.
- **Geändert:** **KI-Entwürfe je Unternehmen:** „Antwortvorschläge automatisch“ lässt sich je Unternehmen ein- und ausschalten.

### Backend

- **Neu:** **Für Programme:** `POST /api/tickets/split/preview` und `/api/tickets/split` (nur Sitzung), `GET/PUT /api/tickets/templates/mine`, `assign` in `/api/tickets/routing`, `away` in `/api/tickets/notifications`, `language` in `/api/tickets/{id}/templates`; Signal `ticket_split` und `ticket_language` in `public/`; Spalte `language` in `crm_contacts`; Suche über alle Module (`register_search`).
- **Neu:** **Zufriedenheit:** Tabelle `tickets_zufriedenheit_ratings` (nur lesen), Ereignis `tickets.rating.submitted`, Vorlage „Zufriedenheit mit Tickets“ in KPI; der Link aus der Mail ohne Anmeldung (`/api/tickets-zufriedenheit/link…`, im Sicherheitsvertrag).

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **Aufteilen** (`split.py`, Router `/tickets/split`, `SplitDialog`): gewählte Kommentare mit Anhängen ins neue Ticket, Verlaufseintrag `split` mit Verweis in beiden, „angelegt“ vor den umgezogenen Kommentaren | 1 Tag | ✅ |
| **Massenänderung** in der Liste (`selectable`, `bulk` der Datentabelle): Status, Priorität, Zuständig, Kategorie, Warteschlange, Erledigen – über `/api/db` in einer Transaktion, jedes Ticket geprüft | ½ Tag | ✅ |
| **Zuteilen reihum und nach Organisation** (`routing.assign_automatically`, `TicketRouting.assign`, `TicketNotifySettings.away`) | 1 Tag | ✅ |
| **Eigene Textbausteine** (`TicketPersonalTemplates`, `TemplateItems`, `PersonalTemplates`) | ½ Tag | ✅ |
| **Sprache des Kontakts** (`Contact.language` im CRM, `language.ticket_language`, `body_en` der Bausteine) | ½ Tag | ✅ |
| **Entwürfe der KI je Unternehmen** (`TicketsKiSettings` als `CompanySettings`, `tickets.ki` 0.3.0) | ¼ Tag | ✅ |
| **Suche über alle Module** (`search.py`) | ¼ Tag | ✅ |
| **`tickets.zufriedenheit`** 0.1.0: Frage nach „erledigt“, Mail mit Link (Geheimnis wie ein Anmeldelink, einmal, 30 Tage), Seite `/tickets/bewertung` ohne Anmeldung, Bewertung im Portal (Platz `kundenportal.ticket`), am Ticket für das Team (`tickets.ticket`), KPI | 1 Tag | ✅ |
| **Demo-Daten**: Kategorien, Warteschlange „Support“ (reihum), Bausteine deutsch/englisch, eigene des Team-Kontos, englische Kontakte, Bewertungen | ¼ Tag | ✅ |
| **Hilfe** ([So geht’s](../../hilfe.md)) | ¼ Tag | ✅ |
| **Sicherheits-Review** der neuen Wege | ½ Tag | ✅ |

Erledigt: 29.10.2026. Migrationen `tickets.0014_aufteilen_reihum`, `crm.0018_kontakt_sprache`,
`tickets_ki.0002_je_unternehmen`, `tickets_zufriedenheit.0001_initial`. Tests: `test_stufe7.py`
(Aufteilen, Massenänderung, reihum, Betreuer, eigene Bausteine, Sprache, Suche, offene Endpunkte),
`tickets.zufriedenheit` (Mail, Link, Portal, Team, aus heißt aus), `tickets.ki` je Unternehmen,
`tickets.helpdesk` aus heißt aus; Vitest für den Verlauf beim Aufteilen.

## Entscheidungen

- **Aufteilen verschiebt, kopiert nicht.** Die Kommentare stehen danach nur im neuen Ticket (wie in
  Freshdesk); der Verweis in beiden hält fest, woher sie kamen. Nur Kommentare – „angelegt“ und
  Statuswechsel bleiben, wo sie geschahen.
- **Das neue Ticket antwortet nicht per Mail.** Es hat keine eigene Unterhaltung; der Kunde liest es im
  Portal. Mit der Mail weiterführen hieße, Empfänger und Unterhaltung mitzunehmen – erst, wenn ein Kunde
  es braucht (`tickets.mail` hört dann auf `ticket_split`).
- **Aufteilen nur aus der Oberfläche, ohne frische Anmeldung.** Es geht nichts verloren und nichts nach
  außen, aber es ordnet Verlauf um – darum nie per Schlüssel oder MCP (`session_only`), gebremst.
- **Reihum ohne Zähler.** Wer in der Warteschlange am längsten kein neues Ticket bekam, ist dran – aus den
  Tickets gerechnet, ohne eigene Tabelle; gleichzeitig angelegte können denselben treffen.
- **Abwesend ist ein Schalter am Konto**, kein Kalender. Eine Abwesenheit aus dem Kalender (Nextcloud,
  Libre Workspace) kommt, wenn der Core Abwesenheiten kennt.
- **Sprache am Kontakt im CRM**, sonst die des Portal-Zugangs derselben Organisation. Die Antwort selbst
  schreibt das Team; übersetzt wird nichts.
- **Zufriedenheit fragt einmal je Ticket** – nicht nach „storniert“, nicht für Tickets aus Deck oder
  Helpdesk. Der Link trägt ein Geheimnis wie der Anmeldelink des Core (`new_secret`, nur der Hash
  gespeichert), nicht einen eigenen Tokenbaustein; er steht hinter `#` und kommt so in kein Protokoll.

## Sicherheits-Review vom 29.10.2026

✅ Eigenes Review der neuen Wege nach `docs/konzept/sicherheit.md` (Aufteilen, Link der Zufriedenheit
ohne Anmeldung, Massenänderung, eigene Bausteine, Sprache). Geprüft, je mit Test:

- **Aufteilen:** Ticket sichtbar und schreibbar, Organisation im CRM sichtbar (sonst 404); nur Kommentare
  **dieses** Tickets (auch eine bekannte Kennung eines fremden Tickets ergibt 400, nichts zieht um); nur
  Sitzung, nie Schlüssel, kein MCP; Bremse; Tickets anderer Systeme halten an; das Portal sieht im neuen
  Ticket nur Öffentliches, den Verweis nie.
- **Massenänderung:** derselbe Weg wie einzeln (`/api/db`), jedes Ticket geprüft, eine Transaktion –
  ein Zuständiger aus einem fremden Unternehmen oder eine fremde Kategorie ändert keines; Tickets fremder
  Unternehmen bleiben unberührt.
- **Zuteilen:** reihum und Betreuer nur aus dem Team des Unternehmens des Tickets, nie Portal-Konten,
  nie Abwesende; Tickets anderer Systeme nie.
- **Eigene Bausteine:** nur das eigene Konto liest und schreibt sie (auch nicht über `render`), nie Portal;
  ein eigenes Kürzel verdeckt keines des Unternehmens.
- **Sprache:** am Kontakt nur `de`, `en` oder leer; aus dem Portal nur ein Zugang **derselben**
  Organisation.
- **Link der Zufriedenheit (ohne Anmeldung):** Geheimnis 256 Bit im Rumpf, nur der Hash in der Datenbank,
  nach dem Bewerten geleert (einmal), 30 Tage, CSRF, Bremse je Adresse, gleiche Antwort für unbekannt,
  abgelaufen, verbraucht und gelöscht; heraus gehen nur Nummer und Betreff; im Ereignis kein Kommentar.
  Im Portal mit `portal_scope` (eigene Organisation, Recht am Anliegen, Schreibrecht, nie Kundenansicht).
  Die Bewertungen liest das Team über `/api/db`, schreiben kann sie niemand. Aus heißt aus.

Gefunden und behoben (mit Test, Commit „Sicherheit: …“): ohne Kontakt ging die Frage nach der
Zufriedenheit an den Portal-Zugang, der das Anliegen angelegt hatte - auch dann, wenn das Team das Ticket
inzwischen einer **anderen** Organisation gegeben hatte; der frühere Kunde hätte Nummer und Betreff
erfahren. Jetzt nur an einen Zugang derselben Organisation (`test_frage_nur_an_zugang_derselben_organisation`).

**Offen:**

- ✅ `projekte.tickets` sollte beim Aufteilen das **aktuelle** Projekt des alten Tickets übernehmen
  (`ticket_split`); heute kommt das neue unter die Nummer des alten (dasselbe Projekt, solange das Ticket
  nicht in ein anderes verschoben wurde). Bei Portal-Zugängen, die nur einzelne Projekte sehen, kann das
  ein anderes sein.
  Erledigt: 30.10.2026 — `projekte.tickets` hört auf `ticket_split` und legt das neue Ticket in das Projekt,
  in dem das alte jetzt steht; die Nummer bleibt unter der des alten. In den Tickets war nichts zu ändern
  (den Platz `ticket_split` in `tickets/public` gab es schon). Test `test_aufteilen.py` der Erweiterung.
- ✅ Zwei Mails beim Erledigen: das Kunden-Portal meldet „Status erledigt“, die Zufriedenheit fragt eigens –
  zusammenlegen, wenn Kunden es stört.
  Erledigt: mit Kunden-Portal 0.6 - bekommt der Empfänger die Mail „Status erledigt“, steht der Link zur
  Bewertung darin (`register_done_mail_part`), die eigene Mail entfällt.
