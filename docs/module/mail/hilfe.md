# So geht’s: Mail

Die Anleitung für alle, die in der WebSuite **Mails** lesen, zuordnen und beantworten. Das „?“ oben
rechts führt von jeder Seite von Mail an die passende Stelle hier.

Mail holt die Mails Ihrer Postfächer ab; sie bleiben auf dem Mailserver. Handy und Mailprogramm laufen
weiter wie bisher – die WebSuite löscht dort nichts.

## Mails finden

In der Seitenleiste:

- **Eingang** – alle Unterhaltungen der Postfächer, die Sie lesen dürfen, die neueste oben.
- **Ohne Zuordnung** – was noch an keinem Kunden oder Ticket hängt.
- Darunter **Postfächer** – je Postfach nur dessen Unterhaltungen.

Das Suchfeld über der Liste sucht in Betreff, Absender und Text. Eine Unterhaltung finden Sie auch von
überall über die Suche in der Kopfzeile (⌘K bzw. Strg+K) – nach Betreff und Absender.

Das Roboter-Symbol (**Automatische Mail** – Abwesenheit, Liste, Rückläufer) heißt: Diese Mail wird nie
zugeordnet und nie automatisch beantwortet.

## Eine Unterhaltung lesen

Ein Klick auf eine Zeile öffnet die Unterhaltung: alle Mails dazu untereinander, Ihre eigenen Antworten
mit dem Symbol **Gesendet** (Papierflieger) und dem Namen, wer sie geschrieben hat.

- Mails, die als HTML kamen, zeigt die WebSuite so, wie der Absender sie gestaltet hat – abgeschottet
  von der übrigen Seite, ohne Skripte und ohne Formulare. Das Symbol neben der Uhrzeit (**Als Text
  zeigen** bzw. **Als HTML zeigen**) schaltet zwischen beiden Ansichten um.
- **Bilder von außen** sind zunächst blockiert – sie verraten dem Absender, dass und wann Sie die Mail
  lesen. Über der Mail steht dann „… Bilder blockiert“; **Bilder laden** holt sie über die WebSuite,
  Ihr Browser spricht dabei nie mit dem Absender.
- Ein **Link** in einer HTML-Mail öffnet sich in einem neuen Tab; bevor Sie klicken, zeigt der Tooltip
  das Ziel.
- Zitate früherer Mails sind eingeklappt: **Zitat zeigen** klappt sie auf.
- **Anhänge** stehen unter der Mail; der Pfeil daneben lädt sie herunter.
- Ein **rotes Schild am Absender** heißt: Ihr Mailserver hat den Absender nicht bestätigt, die Adresse
  kann gefälscht sein. Solche Mails werden nicht automatisch zugeordnet – prüfen Sie sie, bevor Sie
  sie von Hand einem Kunden zuordnen.

## Zuordnen

Rechts neben der Unterhaltung steht die **Zuordnung** – zu welcher Organisation, welchem Kontakt oder
Ticket die Mail gehört. Steht dahinter **nach Adresse**, hat die WebSuite sie selbst zugeordnet.

1. Das **+** (**Zuordnen**) wählen.
2. Organisation, Kontakt oder Ticket suchen und wählen.

Das **×** neben einem Eintrag nimmt die Zuordnung wieder weg. Welche Ziele es gibt, hängt an den
Erweiterungen: **Mails im CRM** (CRM → Einstellungen → Erweiterungen) ordnet Mails den Organisationen zu
und zeigt sie dort in der Karte „Mails“; **Tickets per Mail** (Tickets → Einstellungen) macht aus Mails
an gewählte Postfächer Tickets.

## Antworten

Unter der Unterhaltung steht das Feld **Antwort an …** – mit der Adresse, an die die Antwort geht.

1. Den Text schreiben.
2. **Antworten.** Die Antwort geht aus dem Postfach der Unterhaltung hinaus und steht danach in der
   Unterhaltung.

Das Feld sehen Sie nur mit dem Recht **Mails senden** und solange das Postfach abgerufen wird. Bittet
eine Mail um Antwort an eine fremde Domain, geht die Antwort trotzdem an den Absender – das „i“ neben
**Antwort an …** sagt es.

## Wer was sieht

- **Mails lesen** – Eingang und Unterhaltungen der Postfächer, die für Ihre Gruppe freigegeben sind;
  zuordnen.
- **Mails senden** – dazu aus diesen Postfächern antworten.

Die Rechte vergibt ein Administrator unter **Einstellungen → Gruppen**. Administratoren sehen jedes
Postfach. Postfächer eines anderen Unternehmens sehen Sie nur, wenn sie **für alle Unternehmen** gelten.

## Postfächer einrichten

Unter **Postfächer verwalten** (nur Administratoren; die App fragt dabei nach Ihrer Anmeldung):

1. **Postfach anlegen.**
2. Unter **Verbindung (Server und Zugang)** eine Verbindung der Art „Postfach (IMAP/SMTP)“ wählen oder
   anlegen: IMAP- und SMTP-Server, Benutzername, Passwort (bei Google und Microsoft ein App-Passwort),
   Absenderadresse. Ohne SMTP-Server liest das Postfach nur.
3. Festlegen, wer die Mails sieht: **Für alle Unternehmen** oder nur das gewählte; **Alle mit dem Recht
   „Mails lesen“** oder nur die genannten **Gruppen**.
4. **Ordner** (meist `INBOX`), **Am Server als gelesen markieren** (aus: der Abruf ändert am Server
   nichts) und **Nur geprüfte Absender zuordnen** – **Wenn der Server prüft**, **Immer** oder **Aus**.
5. **Kennung des Mailservers** – wie sich Ihr Mailserver in der Kopfzeile `Authentication-Results`
   nennt (etwa `mx.firma.de`, steht in jeder empfangenen Mail ganz oben). Eingetragen zählen nur seine
   Prüfungen; eine Kopfzeile, die ein Absender selbst mitschickt, nie. Leer lassen, wenn Sie sie nicht
   kennen.
6. **Grenze je Tag (MB)** – so viel holt der Abruf an einem Tag aus diesem Postfach (Vorgabe 500 MB).
   Ist sie erreicht, bleibt der Rest am Server und kommt am nächsten Tag; der rote Punkt sagt es.
7. **Speichern.**

In der Liste der Postfächer zeigt der Punkt den letzten Abruf (grün in Ordnung, rot gescheitert – der
Tooltip sagt warum – auch, wenn die Grenze des Tages erreicht ist oder ein Abruf zu lange dauerte; der
Rest kommt dann beim nächsten Abruf). Die Symbole daneben: **Verbindung prüfen** (meldet sich an, ohne etwas zu senden),
**Jetzt abrufen**, **Postfach bearbeiten**, **Entfernen**. Entfernen löscht die hier abgeholten Mails;
am Mailserver bleibt alles. Mit **Abrufen** aus kommen keine neuen Mails, die abgeholten bleiben lesbar.

## Einstellungen

Unter **Mail → Einstellungen** (Administratoren) legt **Alle … Minuten** fest, wie oft die Postfächer
abgerufen werden; 0 heißt nur von Hand (**Jetzt abrufen** unter **Postfächer verwalten**).
