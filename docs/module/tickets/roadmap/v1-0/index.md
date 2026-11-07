# Ticket 1.0 — Support per Mail, im Team

**Status:** ◐ alle Punkte für 1.0 erledigt (30.10.2026), es bleibt das Ausrollen. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Verlauf und Papierkorb, Suche, Fristen) +
[Mail](../../../mail/index.md) 0.1 (Postfach lesen und senden). Davor schließt
[0.5](../v0-5/index.md) (Fristen, Formular ✅) ab; Live-Chat aus 0.5 sowie
[0.3](../v0-3/index.md) Talk und WhatsApp sind Erweiterungen und nicht nötig für 1.0.

**Heute (0.3):** Tickets an Organisation und Kontakt, Status, Priorität, Zuständiger, Verlauf mit
interner Notiz und Antwort an den Kunden, Anhänge, Fristen (SLA) mit Ampel, Formulare der
Webseite, Kunden-Portal, Deck und Helpdesk als Quelle, KI-Entwürfe; 131 Tests. Es fehlt der
wichtigste Eingang des Supports: die Mail — und was ein Team mit vielen Tickets braucht.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Mail-Eingang:** Mail an support@ wird Ticket an der Organisation (über die Absenderadresse im CRM), Antwort des Kunden auf eine Ticket-Mail landet im Verlauf (Kennung im Betreff); Antworten gehen als Mail hinaus | 3 Tage + Mail 0.1 | ✅ |
| **Textbausteine:** Vorlagen für Antworten mit Platzhaltern (Name, Ticketnummer), je Team und persönlich | 1 Tag | ✅ je Unternehmen ([0.6](../v0-6/index.md)), persönlich und je Sprache ([0.7](../v0-7/index.md)) |
| **Warteschlangen und Kategorien:** Kategorie am Ticket, Warteschlange je Gruppe, Zuweisung nach Regel (Kategorie, Organisation) oder reihum | 2 Tage | ✅ Kategorie, Warteschlange, Regel je Kategorie und Postfach ([0.6](../v0-6/index.md)); nach Organisation und reihum ([0.7](../v0-7/index.md)) |
| **Geschäftszeiten in den Fristen:** Fristen zählen nur Arbeitszeit, Feiertage je Bundesland | 1 Tag | ✅ Feiertage als Liste je Unternehmen ([0.6](../v0-6/index.md)) |
| **Zusammenführen und Aufteilen:** Doppeltes Ticket in ein anderes mit Verlauf, Teil eines Tickets als neues | 1½ Tage | ✅ Zusammenführen ([0.6](../v0-6/index.md)), Aufteilen ([0.7](../v0-7/index.md)) |
| **Massenänderung:** Status, Zuständiger, Priorität, Kategorie für die Auswahl | ½ Tag | ✅ [0.7](../v0-7/index.md), dazu Warteschlange und Erledigen |
| **Verlauf je Feld und Papierkorb** über den Core: wer hat Status, Zuteilung, Text geändert; ein gelöschtes Ticket kommt zurück | ½ Tag | ✅ |
| **Benachrichtigungen** an Bearbeiter (neu zugeteilt, Antwort des Kunden, Frist droht), je Konto einstellbar | 1 Tag | ✅ [0.6](../v0-6/index.md) |
| **Einstellungen je Unternehmen** ([Core 1.3.5, Stufe 6](../../../../roadmap/v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen)): Entwürfe der KI (`tickets.ki`), Kategorien und Textbausteine je Unternehmen über `CompanySettings` | 1 Tag | ✅ Kategorien, Textbausteine, Geschäftszeiten ([0.6](../v0-6/index.md)); Entwürfe der KI ([0.7](../v0-7/index.md)) |
| **Gespeicherte Ansichten** („Meine offenen“, „Ohne Zuständigen“), Zähler in der Seitenleiste | ½ Tag | ✅ [0.6](../v0-6/index.md) |
| [**Alle Tickets einer Organisation:**](#alle-tickets-einer-organisation) „Die neuesten 50 …“ an der Karte im CRM führt zur Liste, gefiltert auf die Organisation (Chip, entfernbar) | Stunden | ✅ |

Erledigt (28.10.2026, [Mail 0.1](../../../mail/roadmap/v0-1/index.md)): Erweiterung `tickets.mail` -
Mails an gewählte Postfächer werden Tickets an der Organisation des Absenders, Antworten des Kunden
landen im Verlauf (Unterhaltung oder „[Ticket …]“ im Betreff), Antworten an den Kunden gehen als Mail
in derselben Unterhaltung hinaus (Recht „Mails senden“, Wiederholen bei Fehlern); automatische Mails
werden nie Tickets. Tests mit nachgebautem SMTP und Ende zu Ende gegen einen echten Mailserver (siehe Tests).

Erledigt (29.10.2026, Core [1.3.8](../../../../roadmap/v1-3-8/index.md#verlauf-und-papierkorb-je-datensatz)):
Knopf „Änderungen“ am Ticket, Löschen legt mit Verlauf und Anhängen in den Papierkorb, die Nummer
bleibt vergeben, Mail, Formulare, NocoDB und andere Abgleiche legen ein gelöschtes Ticket nicht neu
an, Zusammenführen löscht endgültig; im Portal ist es weg.

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`tickets.zufriedenheit`**: nach „erledigt“ eine Frage mit 1–5 Sternen an den Kunden, Auswertung in [KPI](../../../kpi/index.md) | 1 Tag | ✅ [0.7](../v0-7/index.md): Portal und Link in der Mail, Vorlage in KPI |
| **`tickets.zeiten`**: Zeit am Ticket erfassen — kommt mit dem Modul [Zeiterfassung](../../../zeiterfassung/index.md), nicht hier | — | ○ |
| [**`tickets.wissen`**](wissen.md): Fragen im Team, Themen und Wissen daraus – Artikel, Lektion, Video; Antworten auch für das Portal und die KI (FAQ) | ca. 14 Tage | ○ |
| **`tickets.chat`** (Live-Chat aus [0.5](../v0-5/index.md)), Talk und WhatsApp aus [0.3](../v0-3/index.md) | in 0.3/0.5 | ○ |
| Bestehende (`helpdesk`, `ki`, `nextcloud_deck`, `nocodb`) bleiben | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Sicherheit des Mail-Eingangs:** Absender nicht vertrauen (nur Zuordnung, keine Rechte), Anhänge nie als Seite ausliefern, Schleifen mit Abwesenheitsnotizen verhindern; Review | 1½ Tage | ✅ |
| **Tests:** Mail → Ticket → Antwort → Mail (mit Mailpit), Fristen über Wochenende, Zusammenführen | 1½ Tage | ✅ Erledigt 29.10.2026: Ende zu Ende gegen GreenMail statt Mailpit (Mailpit kann kein IMAP), `npm run test:mail` — Abruf per IMAP über TLS, Ticket an der Organisation, Antwort mit „[Ticket …]“ und `In-Reply-To` beim Kunden, seine Antwort im selben Ticket, Fremder mit Nummer → eigenes Ticket ([Befehle](../../../../backend/entwicklung.md#tests-mit-postgresql-und-mail)); Fristen über Wochenende und Zusammenführen ✅ |
| **Leistung:** 100 000 Tickets, Liste und Suche unter einer Sekunde | ½ Tag | ✅ gemessen 29.10.2026 ([Leistungstest](../../../../backend/leistung.md)): Liste 234 ms, Suche 303 ms, 10/11 statt 60/61 Abfragen seit [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#verknüpfte-spalten-in-apidb-in-einer-abfrage); mit den neuen Wegen 30.10.2026 ([unten](#leistungstest-vom-30102026)) |
| **Review** mit dem Sicherheits-Review (Rechte, Unternehmen, Portal, Mail-Eingang, Uploads, Zeitpläne, Schlüssel) | ½ Tag | ✅ 30.10.2026 ([unten](#sicherheits-review-vom-30102026)) |
| **Fristen neu rechnen im Zeitplan:** nach dem Ändern der Fristen nicht alle offenen Tickets in der Anfrage (aus dem [Review von 0.6](../v0-6/index.md#sicherheits-review-vom-28102026)) | ½ Tag | ✅ 30.10.2026 |
| **Mails** an Kunden auf Deutsch und Englisch nach Sprache des Kontakts | ½ Tag | ✅ [0.7](../v0-7/index.md): Sprache am Kontakt (sonst Portal-Zugang), Textbausteine je Sprache, Mails der Zufriedenheit und des Portals in der Sprache des Empfängers |
| **Handy:** Ticket lesen und antworten bei 390 px, mit Textbausteinen | ½ Tag | ✅ Bildschirmfotos 28.10.2026 |
| **Doku für Nutzer:** Postfach anbinden, Warteschlangen, Fristen | ½ Tag | ✅ [So geht’s](../../hilfe.md) |

Erledigt (28.10.2026, Review [Mail 0.1](../../../mail/roadmap/v0-1/index.md#sicherheits-review-vom-28102026)):
eine Mail hängt sich nur an ein Ticket (Nummer im Betreff oder Unterhaltung), wenn ihr Absender
schon dazugehört - er legte es an, schrieb schon darin oder ist Kontakt der Organisation - und der
Mailserver ihn bestätigt hat; sonst neues Ticket bzw. ohne Zuordnung, nie wieder offen. Antworten gehen
an den beim Anlegen festgehaltenen Empfänger und nur, wenn der Kommentar in der Oberfläche entstand
(nie per API-Schlüssel oder MCP). Von Hand zuordnen braucht Schreibrecht am Ticket.

Erledigt (28.10.2026, [0.6](../v0-6/index.md)): Textbausteine, Kategorien und Warteschlangen mit
Regel, Ansichten „Mir zugeteilt“, „Meine Gruppe“, „Nicht zugeteilt“, Geschäftszeiten in den Fristen,
Zusammenführen (mit Review), Benachrichtigungen, Nutzer-Hilfe mit „?“.

Erledigt (29.10.2026, [0.7](../v0-7/index.md)): Aufteilen, Massenänderung, Zuteilen reihum und nach
Organisation, eigene Textbausteine, Sprache des Kontakts, Entwürfe der KI je Unternehmen, Suche über alle
Module, `tickets.zufriedenheit`, Demo-Daten dazu.

Erledigt (30.10.2026): **Fristen neu rechnen im Zeitplan** - das Speichern der Fristen (`PUT`/`DELETE
/api/tickets/sla`) rechnet bis zu 500 offene Tickets gleich, in Schüben zu 500 je Abfrage; bei mehr
legt es einen Auftrag je Unternehmen an (`TicketSlaRefresh`, Migration `tickets.0015_fristen_im_zeitplan`),
den der Zeitplan `tickets.sla.refresh` (jede Minute, Kennung des Moduls) abarbeitet - ein Auftrag, der
während des Laufs neu kommt, bleibt für den nächsten. Die Einstellungen sagen es im Toast. Die Meldung
verstrichener Fristen (`tickets.sla`) rechnet ohnehin frisch. Neuer Messpunkt `tickets.sla.save` im
Leistungstest; Tests in `test_sla.py`. Die Mail „Status erledigt“ trägt seit
[Kunden-Portal 0.6](../../../kunden-portal/index.md) den Link der Zufriedenheit - eine Mail statt zwei
(offen aus [0.7](../v0-7/index.md)).

## Sicherheits-Review vom 30.10.2026

Sicherheits-Review über das Modul mit allen Erweiterungen und die Wege des Kunden-Portals zu
den Tickets; jeder Fund nachgeprüft und mit einem Test behoben, der ohne die Behebung scheitert.

- ✅ **Formulare der Webseite:** Feldwerte in fester Rechenzeit, zu tief Verschachteltes abgelehnt (gilt
  auch für die Kampagnen, `core/backend/platform/webforms.py`). Die E-Mail eines Formulars ist nicht
  bestätigt und ordnet - wie beim Mail-Eingang - kein Ticket mehr einer Organisation zu; die Beschreibung
  nennt den passenden Kontakt im CRM, zugeordnet wird von Hand. Die Antwort an das Formular nennt keine
  Nummer, ohne Geheimnis ist die Einsendung je Adresse gebremst. Verwalten nur mit Sitzung, Anlegen,
  Geheimnis, neue Adresse und Löschen frisch angemeldet.
- ✅ **Sicherung:** die Dateien der Anhänge folgen denselben Grenzen wie ihre Zeilen.
- ✅ **Kunden-Portal:** Anhänge nur an Anliegen, die der Kunde sieht; Anliegen, Antworten und Uploads je
  Zugang gebremst, Dateien mit einer Grenze je Tag.
- ✅ **Auswertungen (KPI):** Ereignisse nur aus Modulen, die das Konto sieht (`event_query` mit `user`).
- ✅ **Abgleiche:** eine Datei, die hier nicht angenommen wird, hält den Abgleich nicht an; der Helpdesk lädt
  Dateien nur bis zur Grenze, sein Link wird nur als Web-Adresse ein Link.
- ✅ **Zufriedenheit:** die Frage geht an den Kontakt nur, solange er zur Organisation des Tickets gehört.

Erledigt: 30.10.2026. Ohne offene Punkte; Hinweis ohne Sicherheitsfolge: ein Kontakt einer anderen
Organisation lässt sich am Ticket wählen (Datenqualität, kein Zugriff).

## Alle Tickets einer Organisation

Seit dem [Leistungstest](#leistungstest-vom-30102026) zeigt die Karte „Tickets“ an der Organisation im CRM
je die neuesten 50; der Satz „Die neuesten 50 - alle in der Liste der Tickets.“ war nur Text.

✅ **Erledigt:** 30.10.2026 — der Satz ist ein Link auf `/tickets?organisation=<id>` (`organizationHref`,
kodiert, über `appPath`). Die Liste filtert am Server über `/api/db` (`organization_id=eq.…`) mit
denselben Rechten wie ohne Filter; der Filter steht als Chip „Organisation: <Name>“ über der Liste, das
Kreuz entfernt ihn (Baustein aus [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#filter-aus-einem-link-karten-nach-der-richtlinie)).
Eine Kennung, die keine ist, gibt 400 statt 500. **Tests:** `lib/views.test.ts` („Tickets einer
Organisation“), `test_unternehmen.py::test_filter_nach_organisation_mit_denselben_rechten`, im Browser
`frontend/browser/tickets.browser.mjs` (Link → Chip → entfernen; mit `TICKETS_FOTOS` Bildschirmfotos).

## Leistungstest vom 30.10.2026

`npm run leistung -- --scale 1000` (SQLite, 100 022 Tickets, 210 110 Einträge, eine Organisation mit 5 000
Anliegen): alle Messpunkte der Tickets und des Portals unter ihren Grenzen ([Leistungstest](../../../../backend/leistung.md#ergebnis-vom-30102026-tickets-10)).

- ✅ **Tickets einer Organisation:** die Karte im CRM lud alle Tickets (5 000: 460 ms); jetzt offene und
  erledigte je die neuesten 50 mit der Zahl aller (51 und 44 ms).
- ✅ **Fristen speichern** (`tickets.sla.save`): 16 ms bei 78 900 offenen Tickets - der Auftrag geht an den
  Zeitplan. Ein Lauf von `tickets.sla.refresh` rechnet 41 300 geänderte Fälligkeiten in 9 s, alle 78 900 in
  rund 17 s (jede Minute, in Schüben zu 500).
- ✅ **Fristen melden** (`tickets.sla`, alle 5 Minuten): nur Tickets mit offener Frist, in Schüben nach
  Kennung und nur mit den nötigen Spalten - 3,0 statt 4,3 s, ohne alle offenen Tickets im Speicher.

Erledigt: 30.10.2026. Kein fehlender Index: Liste, Filter und Suche bleiben unter 300 ms.

**Aufwand bis 1.0:** etwa 2–3 Tage nach 0.7.

**Fertig, wenn** eine Mail an das Support-Postfach als Ticket an der richtigen Organisation
landet, in der richtigen Warteschlange liegt, mit Textbaustein beantwortet wird, die Antwort des
Kunden im Verlauf ankommt und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
