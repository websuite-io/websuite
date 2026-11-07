# Mail

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** 🚧 Beta seit 28.10.2026 · **Art:** App · **Repository:** im Core-Repository, eigenes folgt

Mail holt die Mails von Postfächern ab, zeigt sie als Unterhaltungen, ordnet sie Kunden zu und
antwortet aus dem Postfach. Es ist der Unterbau für den Mail-Verlauf im [CRM](../crm/index.md) und
den Mail-Eingang der [Tickets](../tickets/index.md); ein voller Mail-Client (Ordner, Entwürfe,
Signaturen) ist es nicht. Die Mails bleiben auf dem Mailserver; die WebSuite hält einen
Zwischenstand und löscht am Server nichts. Fällt sie aus, geht keine Mail verloren, Handy und
Thunderbird laufen weiter.

Roadmap: [Mail](roadmap/index.md).

## Was es kann (0.1)

| Seite | Was |
|---|---|
| **Eingang** (`/mail`) | Unterhaltungen, neueste zuerst; Suche in Betreff, Absender und Text; je Postfach und „Ohne Zuordnung“ in der Seitenleiste |
| **Unterhaltung** (`/mail/thread/<id>`) | alle Mails des Threads - als HTML, wenn sie so kamen (abgeschottet, Bilder von außen erst auf „Bilder laden“, seit 30.10.2026), umschaltbar auf Text (Links nur über `safeHref`, Zitat eingeklappt); Anhänge zum Herunterladen; rechts die Zuordnung (von Hand ändern), darunter „Antworten“ |
| **Postfächer verwalten** (`/mail/postfaecher`, Administratoren) | anlegen, Verbindung prüfen, jetzt abrufen, ändern, entfernen; Stand des letzten Abrufs als Punkt |
| **Einstellungen** (`/mail/einstellungen`) | Abstand des Abrufs, Erweiterungen schalten (`ModuleExtensions`), Platz `mail.settings` |
| **Suche in der Kopfzeile** (⌘K, seit 30.10.2026) | Unterhaltungen nach Betreff und Absender, je Unterhaltung ein Treffer; nur Postfächer, die das Konto lesen darf, nur in der Oberfläche (nie mit API-Schlüssel) |

### Postfach = Verbindung + Freigabe

- Die **Verbindung** (Art „Postfach (IMAP/SMTP)“, Einstellungen → Verbindungen oder direkt im Dialog)
  trägt Server, Ports, Verschlüsselung (SSL/TLS oder STARTTLS), Benutzer, Passwort bzw.
  App-Passwort, Absenderadresse und -name. Das Passwort verlässt den Server nie. Anlegen und ändern
  nur ein Administrator mit frischer Anmeldung, nie mit API-Schlüssel (Core). „Prüfen“ meldet sich bei
  IMAP und SMTP an, ohne etwas zu senden.
- Das **Postfach** in Mail sagt, welche Verbindung abgerufen wird, wem es gehört (einem Unternehmen
  oder allen), welche Gruppen es lesen (`*` alle mit dem Recht, leer nur Administratoren), welcher
  Ordner, und ob abgeholte Mails am Server als gelesen markiert werden (Vorgabe: nein, nur lesen).
  Dazu (seit 30.10.2026) die **Kennung des Mailservers** (siehe „Absender prüfen“) und die **Grenze je
  Tag** (Vorgabe 500 MB): mehr holt der Abruf an einem Tag nicht, der Rest bleibt am Server und kommt am
  nächsten Tag.

### HTML-Ansicht

Fremdes HTML ist Daten, nie Teil der Seite - drei Schichten, jede hält allein:

1. **Bereinigt mit [`nh3`](https://pypi.org/project/nh3/)** (html5ever, der Parser der Browser) beim
   Abholen und noch einmal vor dem Zeigen: nur eine Liste von Tags und Attributen; keine Skripte,
   Formulare, Rahmen, `<style>`-Blöcke, Ereignis-Attribute; Stile nur mit erlaubten Eigenschaften (keine
   Hintergrundbilder, kein `position`); Links nur `http`, `https`, `mailto`, mit `target="_blank"`,
   `noopener noreferrer` und dem Ziel als Tooltip; Bilder nur eingebettet (`data:image/…`, ohne SVG) oder
   von außen.
2. **Bilder von außen blockiert** - die Ansicht sagt, wie viele. Erst **Bilder laden** (POST) lässt den
   *Server* sie holen: nur Ziele im Internet (`public_only`), ohne Cookies, höchstens 30 Bilder, je 2 MB,
   zusammen 8 MB, 15 Sekunden, Typ am Inhalt (PNG, JPEG, GIF, WebP); eingebettet als `data:`. Der Browser
   spricht nie mit dem Absender.
3. **Abgeschottet im Browser:** `iframe` mit `srcdoc` und `sandbox="allow-popups
   allow-popups-to-escape-sandbox"` - ohne `allow-scripts`, ohne `allow-same-origin` -, dazu im Dokument
   die CSP `default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:; form-action
   'none'`. Nie `{@html}`.

Mails, die vor 0.2 abgeholt wurden, haben nur die Text-Ansicht. Fehlt `nh3` (Installation ohne die
Abhängigkeit), gibt es keine HTML-Ansicht, nur Text.

### Rechte

| Recht | Erlaubt |
|---|---|
| `mail.read` „Mails lesen“ | Eingang und Unterhaltungen der Postfächer, deren Gruppe man ist; zuordnen; Karte „Mails“ im CRM |
| `mail.send` „Mails senden“ | aus einem dieser Postfächer antworten - auch über eine Antwort im Ticket (`tickets.mail`) |

Administratoren haben beide und sehen jedes Postfach. Postfächer eines anderen Unternehmens sieht
niemand, der nicht zu ihm gehört (außer „für alle Unternehmen“).

### Absender prüfen

Den Absender (`From`) einer Mail kann jeder schreiben. Mail und seine Erweiterungen nehmen ihn
darum nur beim Wort, wenn der **eigene Mailserver** ihn bestätigt hat:

- **Woher:** die oberste Kopfzeile `Authentication-Results` (RFC 8601), die der Mailserver beim
  Empfang setzt. Trägt das Postfach die **Kennung des Mailservers** (authserv-id, etwa `mx.firma.de`;
  mehrere mit Komma), zählt die oberste Kopfzeile *mit dieser Kennung* - eine mit anderer Kennung kommt
  nicht vom eigenen Server, auch wenn sie zuoberst steht -, und *Wenn der Server prüft* wirkt wie
  *Immer*. Bestanden ist sie mit `dmarc=pass` für die Domain des Absenders oder mit `spf=pass`
  und `dkim=pass`, beide passend zu dieser Domain. Tiefere Kopfzeilen dieser Art zählen nicht - die
  kann der Absender selbst mitschicken.
- **Einstellung am Postfach** „Nur geprüfte Absender zuordnen“: *Wenn der Server prüft*
  (Voreinstellung) - setzt der Server die Kopfzeile, zählen nur bestandene; *Immer* - ohne bestandene
  Prüfung nie; *Aus* - jedem Absender.
- **Ohne bestandene Prüfung** hängt die Mail an keiner Organisation (`crm.mail`), an keinem
  bestehenden Ticket, und ein neues Ticket bekommt keine Organisation (`tickets.mail`) - das Team
  ordnet von Hand zu. Die Unterhaltung zeigt ein Warnzeichen am Absender.
- **Reply-To:** Bittet eine Mail um Antwort an eine andere Domain als die des Absenders, geht die
  Antwort trotzdem an den Absender; die Unterhaltung sagt es neben „Antwort an …“.
- **Ein Name, der wie eine Adresse aussieht** (`chef@firma.de <x@fremd.example>`), wird verworfen; die
  Adresse steht überall mit.

**Empfehlung für den Mailserver:** SPF, DKIM und DMARC beim Empfang prüfen und das Ergebnis als
`Authentication-Results` zuoberst eintragen - und eingehende Kopfzeilen dieser Art mit dem eigenen
Namen entfernen; die Kennung am Postfach eintragen. Das tun Rspamd, OpenDMARC/OpenDKIM mit Postfix, Stalwart, Mailcow, Microsoft 365 und
Google Workspace von selbst. Setzt der Server keine, steht *Wenn der Server prüft* gleich *Aus*; dann
das Postfach nur für Mails von Bekannten nutzen oder *Immer* wählen und von Hand zuordnen.

## Erweiterungen

Mail kennt weder CRM noch Tickets. Was damit verbindet, liegt **im Modul, dessen Plätze es füllt**,
und braucht Mail (`depends_on: ["mail"]`):

| Erweiterung | Liegt in | Was |
|---|---|---|
| [`crm.mail`](../crm/index.md) „Mails im CRM“ | `modules/crm/extensions/mail/` | ordnet neue Mails der Organisation des Absenders zu (Kontakt mit der Adresse, Organisation mit der Adresse, eindeutige Domain der Website - ohne Freemailer); Karte „Mails“ an der Organisation (Platz `crm.organization`); Ziel „Organisation“ für „Zuordnen“ |
| [`tickets.mail`](../tickets/index.md) „Tickets per Mail“ | `modules/tickets/extensions/mail/` | Mails an gewählte Postfächer werden Tickets (an der Organisation des Absenders); Antworten landen im Verlauf (Unterhaltung oder „[Ticket …]“ im Betreff), wenn der Absender zum Ticket gehört (schrieb es an, schrieb schon darin oder ist Kontakt seiner Organisation), ein erledigtes Ticket wird wieder offen; Antworten an den Kunden gehen als Mail an den Empfänger, der beim Anlegen festgehalten wurde - nur, wenn sie in der Oberfläche geschrieben wurden, nie per API-Schlüssel oder MCP; Hinweis am Ticket (Platz `tickets.ticket`), Wahl der Postfächer (Platz `tickets.settings`) |

Automatische Mails (Abwesenheit, Listen, Rückläufer) werden nie zugeordnet, nie Tickets und nie
beantwortet - so entsteht keine Schleife.

## Für Entwickler

**`modules/mail/public/`** (Python): `mail_received` (Signal nach dem Speichern jeder empfangenen Mail,
Argument `message` als `dict`), `register_link_target` (ein Ziel für Zuordnungen: `search`,
`describe`, `allowed`), `link_message`, `linked_targets`, `linked_messages`, `messages_for_target`
(nur, was das Konto lesen darf), `send_reply`, `can_reply`, `attachment_content`, `mailboxes`,
`ingest_raw` und `raw_mail` (Demo-Daten und Tests). Plätze im Browser: `mail.actions`,
`mail.message` (neben einer Unterhaltung), `mail.settings`.

### Backend

| Was | Wo |
|---|---|
| Verbindungsart `mail`, Prüfen, Ziel prüfen (`check_public` des Core, eigene Adressen nur mit „Im eigenen Netz“), TLS mit Zertifikatsprüfung, Fristen, Demo-Sperre | `backend/net.py` |
| Abruf per Zeitplan `mail.fetch` (UID, UIDVALIDITY, `BODY.PEEK`, höchstens 50 je Postfach und Lauf, höchstens 90 Sekunden für den ganzen Abruf, Grenze je Postfach und Tag in Bytes), Thread über Message-ID, In-Reply-To, References | `backend/store.py` |
| Frist für einen ganzen Vorgang (`Deadline`): ein Zeitgeber beendet die Sockets, wenn ein Server tröpfelt | `backend/net.py` |
| HTML-Ansicht: bereinigen (`nh3`), Dokument mit CSP, Bilder von außen über den Server | `backend/htmlview.py`, `frontend/components/MailHtml.svelte` |
| Zerlegen mit Grenzen (25 MB je Mail, Kopf 256 KB, 200 Teile, 12 Ebenen, 20 Anhänge zu je 15 MB), falsche Zeichensätze, HTML → Text | `backend/parse.py` |
| Anhänge: Typ am Inhalt, sichere Endung, `nosniff`, `Content-Security-Policy: sandbox`, Download | `backend/files.py` |
| Antworten: Absender des Postfachs, Kopfzeilen über Django (`EmailMessage`, kein Zeilenumbruch möglich), Thread-Kopfzeilen, Bremse 30 je Konto und 300 je Postfach in der Stunde (gezählt und eingetragen unter Sperre vor dem Senden), Frist 60 Sekunden | `backend/send.py` |
| Wer was sieht: Recht, Gruppen des Postfachs, Unternehmen | `backend/access.py` |
| `/api/mail` - nur mit Sitzung (`session_only`), Postfächer nur Administratoren mit frischer Anmeldung; `/api/crm/mail` und `/api/tickets/mail` ebenso nur mit Sitzung | `backend/api.py` |
| Absender prüfen (`Authentication-Results`, `sender_check`), Datum höchstens einen Tag nach dem Abholen, Reihenfolge und „zuletzt“ nach Abholzeit | `backend/parse.py`, `backend/models.py` |

Tabellen: `mail_mailbox`, `mail_message`, `mail_attachment`, `mail_link`, `mail_mailsettings` - nicht in
`/api/db` und nicht in der Sicherung (die Mails liegen am Server; siehe [Roadmap 0.2](roadmap/v0-2/index.md)).

## Der Weg: eigene Oberfläche, fertige Protokolle

Entschieden am 20.10.2026 nach der Regel
[Eigenes Modul oder nur Backend](../../roadmap/v1-3/anbieter.md#eigenes-modul-oder-nur-backend): kein
fremder Webmailer mit neuem Anstrich, sondern eine Schicht im Backend und die Oberfläche der
WebSuite darauf. 0.1 spricht IMAP und SMTP mit der Standardbibliothek von Python (`imaplib`,
`smtplib`, `email`) - ohne neue Abhängigkeit; 0.2 bringt für die HTML-Ansicht `nh3`. Später:

- **JMAP** (RFC 8620/8621, Stalwart, Fastmail) als zweiter Übersetzer in dasselbe Modell.
- **OAuth** für Google und Microsoft statt App-Passwort.
- Ein eigener Client (Ordner, Entwürfe, Signaturen, Filter) erst, wenn Nextcloud Mail im Alltag nicht
  reicht.

### Geprüfte Alternativen

| Werkzeug | Was | Warum nicht als Grundlage |
|---|---|---|
| [Cypht](https://github.com/cypht-org/cypht) | leichter Webmailer in PHP, IMAP, JMAP, EWS, LGPL | die Oberfläche ist seine; ändern hieße ein PHP-Projekt pflegen. **Brauchbar als Zwischenlösung im Fenster** |
| [Bulwark / JMAP Webmail](https://github.com/rotterp/webmail) | Next.js, Mail, Kalender, Kontakte, AGPL | nur JMAP, eher schwer |
| Roundcube | PHP, nur IMAP | kein JMAP, zuletzt mehrere schwere Sicherheitslücken |
| `IMAPClient` | ausgereifte IMAP-Bibliothek | für 0.1 reicht `imaplib`; mit `CONDSTORE`/`IDLE` (0.2) wieder prüfen |
