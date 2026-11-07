# Module für Aufgaben, Apps als Anbieter

**Status:** ○ geplant. Gewünscht am 19.10.2026.

**Ein Modul steht für eine Aufgabe, nicht für ein Programm.** Es gibt kein Modul „Nextcloud“
und auf Dauer kein Modul „ERPNext“. Es gibt Module wie **Kalender**, **Mail**, **Aufgaben**,
**Dateien**, **Buchhaltung** und **HR**. Jedes davon kann für sich allein arbeiten, mit eigenen Daten in
modulstack.app. Oder es wird über eine **Erweiterung** an eine App angebunden, den **Anbieter**:
Nextcloud, Paperless-ngx, ERPNext, Google und andere. Dann liegen die Daten dort, und die
WebSuite arbeitet mit ihnen.

**Eine Verbindung ist keine App** (entschieden am 19.10.2026): ERPNext, Umami, NocoDB stehen
nicht im App-Menü und nicht als Kachel, sondern hinter den Modulen, die sie nutzen. Wer eine App
wie Nextcloud trotzdem öffnen will, bekommt sie über Libre Workspace oder trägt sie unter
Einstellungen → Module und Apps ein ([Apps](apps.md)).

## Beispiele

| Modul | Allein (eigene Daten) | Mit Anbieter (Erweiterung) |
|---|---|---|
| **Kalender** | Termine in modulstack.app | Nextcloud (CalDAV), Google Kalender, Microsoft 365 |
| **Mail** | — (braucht immer einen Anbieter) | IMAP/SMTP, Nextcloud Mail, Google Mail |
| **Aufgaben** | Aufgaben in modulstack.app | Nextcloud Tasks (CalDAV) oder Deck, Google Tasks |
| **Dateien** | Dateien in modulstack.app (`DATA_DIR`) | Nextcloud (WebDAV), Paperless-ngx (Dokumente), Google Drive |
| **HR** | Mitarbeiter, Abwesenheiten in modulstack.app | ERPNext (HRMS) |
| **Buchhaltung** | — oder einfache Rechnungen | ERPNext (heute das Modul `erpnext`, angezeigt als [Buchhaltung](../../module/erpnext/index.md)), DATEV über ERPNext ([Buchhaltung 0.6](../../module/erpnext/roadmap/v0-6/index.md)) |
| **Tickets** | Tickets in modulstack.app (heute) | Nextcloud Deck (heute die Erweiterung `tickets.nextcloud_deck`) |

Die Tickets sind schon so gebaut: das Modul arbeitet allein, die Erweiterung
`tickets.nextcloud_deck` spiegelt Nextcloud Deck. Nach diesem Muster kommen alle weiteren.

## Eigenes Modul oder nur Backend

**Entschieden am 20.10.2026:** Ein eigenes Modul mit eigener Oberfläche gibt es nur, wenn es
**Geschäftsdaten verknüpft, die es sonst nirgends zusammen gibt** – Kunde, Ticket, Projekt,
Vertrag, Rechnung. Alles andere bekommt nur eine **Fähigkeit im Backend**, die andere Module
nutzen, und die Kachel öffnet die App des Anbieters (meist Nextcloud) im Fenster oder als Link.

| Bereich | Fähigkeit im Backend | Kachel öffnet |
|---|---|---|
| Mail | senden (SMTP), Mails eines Kunden lesen (IMAP/JMAP) für CRM und Tickets | Nextcloud Mail – eigener Client erst, wenn das nicht reicht ([Mail](../../module/mail/index.md)) |
| Kalender | Termin anlegen und lesen (CalDAV): Rückruf aus dem CRM, Meilenstein, Widget „Heute“ | Nextcloud Kalender |
| Dateien | Ordner je Kunde und Projekt anlegen, ablegen, anzeigen (WebDAV) | Nextcloud Dateien |
| Chat | Nachricht in einen Raum, etwa „neues Ticket von Firma X“ (Talk-API) | Nextcloud Talk |
| Office | Dokument aus Vorlage erzeugen, etwa ein Angebot | Collabora / OnlyOffice in Nextcloud |
| Kontakte | bleiben im CRM; Abgleich nach Nextcloud Kontakte (CardDAV) fürs Handy | CRM |
| Aufgaben | Aufgabe anlegen (Deck oder Tasks) | Nextcloud Deck |
| Terminbuchung | Buchung wird Lead oder Aktivität im CRM | Cal.com oder Nextcloud-Termine ([CRM 0.7](../../module/crm/roadmap/v0-7/index.md)) |

Eigene Module mit Mehrwert (geplant am 20.10.2026): [Leistungen](../../module/leistungen/index.md) (bis 25.10.2026 „Verträge und Abos“),
[Berichte für Kunden](../../module/berichte/index.md), [Angebote](../../module/angebote/index.md),
[Zugänge der Kunden](../../module/zugaenge/index.md), dazu [Zeiterfassung](../../module/zeiterfassung/index.md).
Als Erweiterungen bestehender Module: Newsletter ([Kampagnen 0.5](../../module/kampagnen/roadmap/v0-5/index.md)),
Telefonie und Terminbuchung ([CRM 0.7](../../module/crm/roadmap/v0-7/index.md)).

## Backend und Oberfläche getrennt wählbar

Je Modul wird an zwei Stellen entschieden:

1. **Woher die Daten kommen** (Backend): eigene Tabellen oder die Erweiterung eines Anbieters.
   Das Backend des Moduls hat immer dieselbe Schnittstelle (`/api/kalender/…`, Werkzeuge für
   MCP, Beiträge zu anderen Modulen). Andere Module wie CRM, Projekte, Tickets und das
   Kunden-Portal arbeiten mit den Terminen, Dateien und Aufgaben und müssen nicht wissen,
   wo sie liegen.
2. **Was man sieht** (Oberfläche), drei Arten:
   - **eigene Seiten** des Moduls, im Design der WebSuite;
   - **die App des Anbieters im Fenster** (iframe), etwa der Kalender von Nextcloud unter
     `/apps/calendar`, wenn sie Rahmen erlaubt;
   - **ein Link** in einem neuen Tab, wenn sie Rahmen verbietet (Google).

   Die Kachel im Dashboard und der Eintrag im App-Menü bleiben gleich, nur das Ziel ändert
   sich. Name und Symbol sind änderbar wie bei jeder App (Einstellungen → Module und Apps).

Beispiel: Kalender mit Nextcloud als Anbieter und Oberfläche „App des Anbieters“. Die Kachel
„Kalender“ öffnet den Nextcloud-Kalender im Fenster. Das Backend liest trotzdem über CalDAV,
damit Termine im CRM an der Organisation stehen, im Projekt als Meilensteine und im Dashboard
als Widget „Heute“.

## Was der Core dafür braucht

| Punkt | Wofür |
|---|---|
| **Anbieter je Modul** | Ein Modul sagt, dass es Anbieter hat; eine Erweiterung meldet sich als Anbieter an (`register_provider(modul, name, …)`). Unter Einstellungen → Module wählt man je Modul „allein“ oder einen Anbieter und dessen Verbindung. Gleichzeitig ist genau ein Anbieter aktiv. |
| **Oberfläche je Modul wählbar** | `register()` im Frontend bekommt neben den eigenen Seiten ein Ziel: `own`, `frame` (Adresse aus dem Anbieter) oder `link`. Kachel, App-Menü und Fenster folgen dieser Wahl. |
| **Verbindungen teilen** | Eine Verbindung „Nextcloud“ dient mehreren Erweiterungen (Kalender, Aufgaben, Dateien, Deck). Das gibt es schon (`core.Connection`). Die Art `nextcloud` zieht dafür aus der Deck-Erweiterung in eine gemeinsame Stelle um. |
| **Rahmen prüfen** | Ob eine App sich einbetten lässt (`X-Frame-Options`, `frame-ancestors`), prüft der Server beim Speichern und schlägt sonst „Link“ vor. |

## Was sich an bestehenden Modulen ändert

- **ERPNext** und die anderen Frappe-Apps (HRMS, Frappe CRM, Helpdesk) laufen auf einer
  Frappe-Instanz mit nur den Apps, die die gewählten Erweiterungen brauchen
  (Modul [Frappe](../../module/frappe/index.md)). ERPNext wird zu Erweiterungen der Aufgaben-Module: `buchhaltung.erpnext`,
  `hr.erpnext` und später `zeiterfassung.erpnext`. Seit 19.10.2026 heisst das Modul in der
  Oberfläche schon **Buchhaltung**, und Verbindungen erscheinen nicht mehr als Apps. Die Arbeit aus
  [ERPNext 0.1](../../module/erpnext/roadmap/v0-1/index.md) bleibt, sie zieht nur um: Client,
  Zuordnung der Kunden und Rechnungen.
- **Tickets** bleiben, wie sie sind; `tickets.nextcloud_deck` ist schon ein Anbieter.
- **Libre Workspace** liefert weiter die Apps des Servers. Wo eine davon Anbieter ist
  (Nextcloud), legt die Einrichtung die Verbindung gleich mit an.

## Reihenfolge

| Schritt | Aufwand | Status |
|---|---|---|
| Core: Anbieter je Modul, Wahl in den Einstellungen, Ziel der Oberfläche (`own` / `frame` / `link`) | 2–3 Tage | ○ |
| Verbindungsart `nextcloud` an eine gemeinsame Stelle (für Deck, Kalender, Aufgaben, Dateien) | Stunden | ○ |
| **Kalender**: Fähigkeit im Backend (CalDAV) und Kachel nach Nextcloud – kein eigenes Modul mit Oberfläche | 2 Tage | ○ |
| **Dateien**: Fähigkeit im Backend (WebDAV, Paperless-ngx) und Kachel nach Nextcloud | 2–3 Tage | ○ |
| **Aufgaben**: Fähigkeit im Backend (Deck/Tasks) und Kachel nach Nextcloud | 1–2 Tage | ○ |
| **[Mail](../../module/mail/index.md)**: zuerst Backend (senden, Mails eines Kunden lesen) und Nextcloud Mail; eigener Client mit IMAP/JMAP erst bei Bedarf | 1 Woche, Client 2–3 Wochen | ○ |
| Modul **HR** und **Buchhaltung**; ERPNext zieht als Erweiterung dorthin | 1 Woche | ○ |
| Anbieter Google (OAuth) für Kalender, Mail, Dateien | 3–4 Tage | ○ |

## Offen

- **Anmeldung beim Anbieter je Person oder fürs Team.** Kalender und Mail gehören meist einer
  Person (eigene Zugangsdaten oder OAuth je Konto), Dateien und HR dem Team. Die
  Verbindungen des Core sind heute nur fürs Team; Verbindungen je Konto kämen dazu.
- **Umziehen zwischen „allein“ und Anbieter.** Was passiert mit den eigenen Daten, wenn man
  später Nextcloud anschliesst: übernehmen, behalten oder wegwerfen?
- **Einmalige Anmeldung im Fenster.** Damit die App des Anbieters im Rahmen nicht nach dem
  Passwort fragt, braucht es dieselbe Anmeldung (OIDC über Libre Workspace).
