# Mail 0.1 — Postfächer, Unterhaltungen, Antworten

**Status:** 🚧 Beta seit 28.10.2026. Gewünscht am 20.10.2026, neu zugeschnitten am 28.10.2026 nach dem
Bedarf von [CRM 1.0](../../../crm/roadmap/v1-0/index.md) (Mail-Verlauf an der Organisation) und
[Ticket 1.0](../../../tickets/roadmap/v1-0/index.md) (Mail-Eingang und -Versand), siehe
[Weg zu 1.0](../../../weg-zu-1-0.md). Braucht Core 1.3 (Verbindungen, Zeitpläne, Rechte, Unternehmen,
Demo-Sperre). Statt einem Konto je Person (früherer Plan) sind es **Postfächer des Teams** mit
Freigabe je Gruppe - das braucht der Support; persönliche Konten kommen mit [0.2](../v0-2/index.md).

## Neu in dieser Version

- **Neu:** **Postfach anbinden:** Unter Mail → Postfächer verwalten tragen Sie Server, Benutzer und Passwort (oder App-Passwort) ein und prüfen die Verbindung mit einem Klick. Sie bestimmen, welche Gruppen das Postfach lesen und ob es einem Unternehmen oder allen gehört.
- **Neu:** **Eingang:** Neue Mails kommen alle paar Minuten von selbst; der Eingang zeigt sie als Unterhaltungen, durchsuchbar nach Betreff, Absender und Text – je Postfach und „Ohne Zuordnung“.
- **Neu:** **Unterhaltung lesen:** Alle Mails eines Gesprächs untereinander, als Text ohne Bilder und Skripte, Zitate eingeklappt, Anhänge zum Herunterladen.
- **Neu:** **Zuordnen:** Mails hängen von selbst an der Organisation des Absenders; von Hand ordnen Sie eine Unterhaltung einer Organisation oder einem Ticket zu – oder nehmen die Zuordnung zurück.
- **Neu:** **Antworten:** Aus der Unterhaltung antworten Sie mit der Adresse des Postfachs; die Antwort steht danach im Gespräch.
- **Neu:** **Mails im CRM:** An der Organisation zeigt eine Karte ihre Mails – empfangene und gesendete.
- **Neu:** **Tickets per Mail:** Mails an ein Support-Postfach werden Tickets an der richtigen Organisation; antwortet der Kunde, steht es im Verlauf. Ihre Antwort an den Kunden geht als Mail hinaus, mit der Nummer des Tickets im Betreff.
- **Neu:** **Demo:** Die Demo bringt ein Postfach „Support“ mit Mails von Kunden mit.
- **Neu:** **Absender prüfen:** Am Postfach wählen Sie „Nur geprüfte Absender zuordnen“. Mails, deren Absender Ihr Mailserver nicht bestätigt, hängen an keiner Organisation und keinem Ticket, bis Sie sie zuordnen; die Unterhaltung zeigt ein Warnzeichen.
- **Geändert:** Bittet eine Mail um Antwort an eine fremde Domain, geht Ihre Antwort an den Absender – die Unterhaltung sagt es. Der Absender steht immer mit Adresse da.
- **Geändert:** Antworten aus einem Ticket gehen an den, der das Ticket per Mail angelegt hat, und nur, wenn Sie sie in der WebSuite schreiben.

### Backend

- **Neu:** **Verbindungsart „Postfach“:** IMAP über SSL/TLS oder STARTTLS, SMTP; Zertifikat immer geprüft, Fristen, Ziele im eigenen Netz nur mit dem Schalter „Im eigenen Netz“, auf einer Demo nie nach außen.
- **Neu:** **Abruf nach UID:** Zeitplan `mail.fetch`, UIDVALIDITY, nur lesen (`BODY.PEEK`), höchstens 50 Mails je Postfach und Lauf; am Server wird nie etwas gelöscht.
- **Neu:** **Robuster Parser:** Grenzen für Größe, Kopf, Teile, Tiefe und Anhänge; falsche Zeichensätze und kaputte Mails werden zu Text statt zu Fehlern; HTML wird bereinigter Text.
- **Neu:** **Für andere Module:** `modules/mail/public/` mit Signal `mail_received`, Zielen für Zuordnungen (`register_link_target`), `send_reply` und `can_reply`; Erweiterungen `crm.mail` und `tickets.mail` in ihren Modulen.
- **Neu:** **Sicherheit:** Rechte `mail.read` und `mail.send`, Gruppen je Postfach, Unternehmen getrennt, `/api/mail` nur mit Sitzung, Anhänge mit `sandbox` und `nosniff`, Kopfzeilen ohne Injection, Bremse beim Senden.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Postfach als Verbindung (Art `mail`): IMAP/SMTP, SSL/STARTTLS, Passwort/App-Passwort, Prüfen-Knopf, eigenes Netz nur mit Schalter | 1 Tag | ✅ |
| Postfach in Mail: Unternehmen oder alle, Gruppen, Ordner, „als gelesen markieren“, an/aus | ½ Tag | ✅ |
| Abruf per Zeitplan nach UID/UIDVALIDITY, Grenzen je Lauf, kein Löschen am Server | 1 Tag | ✅ |
| Parser mit Grenzen (Kopf, Multipart-Bomben, Zeichensätze), HTML → Text, Anhänge am Inhalt erkannt | 1 Tag | ✅ |
| Unterhaltungen über Message-ID, In-Reply-To, References | ½ Tag | ✅ |
| Zuordnung: Ziele von Erweiterungen, automatisch und von Hand | ½ Tag | ✅ |
| Antworten per SMTP mit Thread-Kopfzeilen, Absender des Postfachs, Bremse, Demo gesperrt | ½ Tag | ✅ |
| App: Eingang, Unterhaltung, Postfächer verwalten, Einstellungen (Seitenleiste, Handy, Deutsch/Englisch) | 1½ Tage | ✅ |
| Erweiterung `crm.mail`: Zuordnung nach Kontakt, Adresse, Domain; Karte an der Organisation | ½ Tag | ✅ |
| Erweiterung `tickets.mail`: Mail → Ticket, Antwort des Kunden im Verlauf, Antwort aus dem Ticket per Mail, Wiederholen | 1 Tag | ✅ |
| Tests mit nachgebautem IMAP/SMTP, Sicherheitsvertrag, „aus heißt aus“ | 1 Tag | ✅ |
| [Sicherheits-Review](#sicherheits-review-vom-28102026): Zuordnung zu Tickets, Absender prüfen, nur aus der Sitzung | 1 Tag | ✅ |
| Demo-Daten (Postfach Support, Mails von Kunden) | Stunden | ✅ |

Erledigt: 28.10.2026 - Modul `mail` 0.1.0 (Beta) mit `crm.mail` und `tickets.mail`.

## Sicherheits-Review vom 28.10.2026

✅ Achte Runde (Mail 0.1 mit `crm.mail` und `tickets.mail`). Behoben, je mit Test:

- **Zuordnung zu Tickets:** Nummer im Betreff und Unterhaltung gelten nur für Absender, die schon zum
  Ticket gehören; der Empfänger der Antworten steht fest (`MailTicket`), bestehende Tickets bekamen ihn
  aus der ersten Mail. Siehe [Ticket 1.0](../../../tickets/roadmap/v1-0/index.md).
- **Absender prüfen:** `Authentication-Results` des eigenen Mailservers, Einstellung am Postfach,
  fremdes `Reply-To` wird nicht befolgt ([Absender prüfen](../../index.md#absender-prüfen)).
- **Nur aus der Oberfläche:** Antworten aus Tickets gehen nur hinaus, wenn der Kommentar in einer
  Sitzung entstand; `/api/crm/mail` und `/api/tickets/mail` nur mit Sitzung.
- **Von Hand zuordnen** braucht Schreibrecht am Ziel (Ticket bzw. Organisation).
- **Datum** höchstens einen Tag nach dem Abholen, „zuletzt“ nach Abholzeit; adressartige Namen
  verworfen; „Prüfen“ ohne Wortlaut des Servers; eine nicht gelieferte Mail wird wieder versucht
  (nach drei Versuchen übersprungen, im Protokoll).

**Erledigt:** 28.10.2026.

## Entscheidungen

- **Standardbibliothek statt `IMAPClient`/`jmapc`:** `imaplib`, `smtplib` und `email` reichen für Abruf
  nach UID und Antworten, ohne neue Abhängigkeit. Verbunden wird zur geprüften Adresse, der Name
  bleibt für SNI und Zertifikat (kein DNS-Rebinding).
- **HTML nur als Text:** gespeichert wird nur der bereinigte Text, gezeigt mit Svelte (`{…}`), Links nur
  über `safeHref`. Die HTML-Ansicht im abgeschotteten Rahmen ist ein Punkt in 0.2.
- **Postfach des Teams statt Konto je Person:** Freigabe über Gruppen und das Recht `mail.read`; wer
  antworten darf, über `mail.send` - auch die Antwort aus dem Ticket prüft beides (`can_reply`).
- **Erweiterungen im Modul, dessen Plätze sie füllen:** `crm.mail` und `tickets.mail` liegen im CRM und
  in den Tickets und brauchen Mail; Mail selbst kennt keines der beiden.
- **Nicht in `/api/db`, nicht in der Sicherung:** Mails liegen am Server und sind heikel; alle Wege gehen
  über `/api/mail` mit denselben Prüfungen. Sicherung des Zwischenstands und der Zuordnungen: 0.2.
