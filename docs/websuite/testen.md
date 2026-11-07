# Von Hand testen

Was die automatischen Tests nicht abdecken können: echte Server, echte Geräte, echte Mails, echte
Fremdsysteme. Stand 30.10.2026. Ein Punkt ist erledigt, wenn er hier ✅ bekommt (mit Datum); was
schiefgeht, kommt als Punkt in die Roadmap des Moduls.

Die meisten Punkte setzen die neue Beta auf dem Server voraus (Docker, [`websuite-host`](installation.md)).

## Auf dem Server

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Update im Container** | `websuite-host update`, danach `websuite-host status` | neues Image läuft, Sicherung unter `/var/backups/websuite/<projekt>`, Timer 03:30 aktiv | ○ |
| **Rückweg beim Update** | einmal ein absichtlich kaputtes Image testen (nur auf der Demo) | altes Image und Datenbank kommen zurück | ○ |
| **Sicherung über Libre Workspace** | nächtliche Sicherung abwarten | `websuite-db.dump` und `websuite-dateien.tar.gz` frisch, in der Sicherung von Libre Workspace enthalten | ○ |
| **Gesundheit** | Server → Gesundheit | alle Apps mit ihren Containern/Diensten, Platten, RAM; „Prüfen“ zeigt Logs ohne Passwörter; Bericht lädt herunter | ○ |
| **Ausfall** | eine unwichtige App kurz stoppen (`docker stop …`), nach 2 Minuten wieder starten | Ausfall mit Dauer in der Liste, Widget rot, danach wieder grün | ○ |
| **Uptime Kuma** | API-Schlüssel unter Server → Einstellungen eintragen | Monitore auf der Seite Gesundheit | ○ |
| **Cockpit einrichten** | `sudo websuite-host cockpit --adresse https://cockpit.<domain>`, Block in `/etc/caddy/Caddyfile`, `systemctl reload caddy`; Adresse unter Server → Einstellungen | `ss -ltn` zeigt 9090, 44321, 44322 nur auf 127.0.0.1; Status-Punkt auf Server → Terminal grün | ○ |
| **Cockpit-Terminal öffnen** | aus dem VPN: Server → Terminal → „Terminal öffnen“, mit eigenem Admin-Benutzer anmelden | Cockpit im neuen Tab, Banner vor der Anmeldung, Terminal geht, `sudo -i` geht | ○ |
| **Cockpit von außen gesperrt** | dieselbe Adresse über Mobilfunk ohne VPN | 403 von Caddy, keine Anmeldeseite | ○ |
| **Verläufe** | einige Stunden nach `websuite-host cockpit`: Server → Gesundheit → Verlauf, 1 h / 24 h / 7 Tage | Kurven für CPU, RAM, Last, Platte, Netz; ohne PCP der Hinweis | ○ |
| **SMART** | Server → Gesundheit → Platten (Blech, nicht VM) | jede Platte mit Temperatur und Stunden; ohne `smartmontools` „SMART nicht verfügbar“ | ○ |
| **Updates, Dienste, Timer** | `apt update` auf dem Server, dann Server → Gesundheit | ausstehende Pakete, Sicherheitsupdates oben; Timer mit „zuletzt“ und „nächster Lauf“ | ○ |
| **Protokoll einrichten** | `sudo websuite-host protokoll --tage 90` | auditd läuft, `auditctl -s` zeigt `enabled 2`; Banner bei `ssh`; Server → Protokoll zeigt „auditd · gesperrt · sudo-I/O“ grün | ○ |
| **Anmeldungen** | einmal per SSH mit falschem Passwort, dann richtig; einmal in Cockpit | beide Versuche in Server → Protokoll → Anmeldungen, mit IP | ○ |
| **Befehle** | per SSH `ls /etc`, `mysql -u root -pGeheim -e 'select 1'` | beide unter Befehle, das Passwort als „[geschwärzt]“ | ○ |
| **Befehl im Container** | `docker exec -u www-data <wordpress-container> sh -c 'id'` | erscheint unter Befehle als „www-data“, Art „Container“ | ○ |
| **Sitzung ansehen** | `sudo -i`, ein paar Befehle, `exit`; Server → Protokoll → Sitzungen → „Ansehen“ | Ein- und Ausgabe als Text, ohne Farben; das sudo-Passwort steht nicht darin | ○ |
| **Regeln gesperrt** | `sudo auditctl -D` | scheitert („Operation not permitted“) bis zum Neustart | ○ |
| **Weitergabe einrichten** | Zertifikate und Ziel wie im [Docker-README](../../products/websuite/docker/README.md#protokolle-auf-einem-anderen-server); `sudo websuite-host protokoll --weiterleiten log.<domain>:6514 --ca … --cert … --key …` | `rsyslogd -N1` grün; auf dem Ziel die Prüfnachricht von `websuite-host` unter `/var/log/fern/<host>/`; Server → Gesundheit → Sicherheit: „Weitergabe der Protokolle“ grün, „zuletzt übergeben“ unter 2 Minuten | ○ |
| **Weitergabe läuft** | per SSH anmelden, `sudo -i`, `ls /etc`, `exit` | auf dem Ziel binnen Sekunden: die Anmeldung (`sshd`), die sudo-Zeile mit `TSID`, die Befehle als `type=EXECVE` aus dem Audit-Log | ○ |
| **Ziel kurz weg → Puffer** | auf dem Ziel `systemctl stop rsyslog`, hier 5 Minuten arbeiten, dann wieder starten | währenddessen in der Gesundheit „Wartende Meldungen“ > 0, nach dem Start fließt alles nach (auf dem Ziel fehlt keine Zeile), der Zähler geht auf 0 | ○ |
| **Alarm, wenn es hängt** | Schwelle unter Server → Einstellungen auf 5 Minuten; Ziel stoppen, 10 Minuten warten | Punkt rot mit „Seit über 5 Minuten ging nichts hinüber“, Meldung in der Glocke (nur Administratoren), Ereignis `libreworkspace.protokoll.weitergabe_haengt` im Ereignisprotokoll; nach dem Start wieder grün | ○ |
| **Falsches Zertifikat** | Weitergabe an ein Ziel mit Zertifikat einer fremden CA (oder `--name` falsch) | nichts kommt an, `journalctl -u rsyslog` meldet den TLS-Fehler, die WebSuite zeigt nach der Schwelle „hängt“ | ○ |
| **Weitergabe abschalten** | `sudo websuite-host protokoll --aus` | Datei unter `/var/backups/websuite-host/`, rsyslog läuft weiter; Gesundheit zeigt „Keine Weitergabe eingerichtet“ | ○ |
| **Wazuh** | Manager per Docker Compose auf dem Ziel, Agent hier, Lesezugänge und Verbindungen wie im README | Server → Gesundheit → Sicherheit: Agent „Aktiv“, Alarme der letzten 24 h, zuletzt geänderte Dateien; `touch /etc/websuite-probe` erscheint nach dem nächsten Durchlauf der Dateiintegrität | ○ |
| **Wazuh-Alarm in der Glocke** | Melden ab Stufe 10; hier fünfmal `ssh falsch@localhost` mit falschem Passwort | binnen 5 Minuten Meldung „Wazuh: … neue Alarme“ in der Glocke, Ereignis `libreworkspace.wazuh.alarm` | ○ |
| **Widget Platten** | Dashboard → Widget „Platten“ hinzufügen (als Administrator) | grün „Alle Platten in Ordnung“; mit einer auffälligen Platte gelb mit Name und Wert | ○ |
| **Demo-Instanz** | zweite Installation `/srv/websuite-demo` mit `WEBSUITE_DEMO=1` | Demo-Daten erzeugen, Anmeldeseite zeigt nur Team- und Kundenzugang, „In der Demo nicht möglich“ bei Einstellungen, nachts zurückgesetzt | ○ |
| **HTTPS und Rahmen** | Portal unter der eigenen Adresse öffnen | gültiges Zertifikat; Portal lässt sich nicht in fremde Seiten einbetten | ○ |

## Design

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Knöpfe beim Darüberfahren** | Einstellungen → Darstellung: je Akzent (Blau, Orange, Grün, Violett, Rose, Neutral) hell und dunkel über einen blauen/farbigen Hauptknopf und einen roten Knopf (etwa „Löschen“ im Dialog) fahren | der Hauptknopf wird bei heller Schrift dunkler, bei dunkler Schrift heller, die Schrift bleibt gut lesbar; Orange hat dunkle Schrift; der rote Knopf ist in Ruhe und beim Darüberfahren lesbar | ○ |

## Dashboard

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Echte Kennzahl** | auf der Beta eine Organisation im CRM anlegen; Dashboard → Widget „Kennzahl“, in den Einstellungen „CRM: Organisation angelegt“ | Zahl steigt um 1, Verlauf zeigt heute einen Balken; Konto ohne CRM-Freigabe sieht die Art nicht in der Auswahl | ○ |
| **Aktivität** | Widget „Aktivität“ nach ein paar Handgriffen im CRM und in Tickets | die eigenen Handgriffe mit Namen, „vor … Minuten“; nichts von anderen Konten | ○ |
| **Kalender ohne Quelle** | Widget „Kalender“ mit einem Nextcloud-Kalender, dann die Verbindung unter Einstellungen → Verbindungen löschen | Hinweis „Die Verbindung zu diesem Kalender fehlt“, Administratoren mit Knopf „Verbindungen“ | ○ |
| **30 Widgets am Server** | Seite mit 30 Widgets (`npm run test:browser -- --nur dashboard` baut sie lokal) auf der Beta von Hand anlegen, neu laden | sichtbare Widgets in unter 2 s fertig; am Handy (390 px) bedienbar | ○ |
| **Handy** | Dashboard am echten Handy (iPhone und Android): **Bearbeiten**, ein Widget am Griff mit dem Finger ganz nach unten ziehen und am Rand halten, an der Ecke eines kleinen Widgets nach rechts und zurück ziehen, **Fertig**, neu laden; dann am Rechner ansehen | 2 Spalten, nichts abgeschnitten, nichts scrollt quer; die Seite rollt beim Halten am Rand mit, das Widget landet unten; die Ecke macht es ganz breit bzw. wieder halb; nach dem Neuladen alles wie gezogen; am Rechner ist das ganz breite ein mittleres Widget | ○ |

## Projekte

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Projektseite: Meilensteine und Verbindungen** | Projekt mit Kunde, zwei Meilensteinen (einer mit Frist gestern), Aufgaben mit und ohne Meilenstein und einem Ticket öffnen; einen Meilenstein aufklappen, eine Aufgabe abhaken, „Aufgabe hinzufügen“, Status auf „Erreicht“; hell/dunkel, 390 und 1280 px | in der Mitte nur Meilensteine mit Punkt (überfällig rot), `x/y` und Frist; aufgeklappt Status, Frist, Aufgaben; Toast „„…“ erledigt“; rechts (am Handy darunter) „Verbindungen“ mit Kunde, Ordner, Tickets, Bausteinen; Liste, Board, Zeitplan über den Umschalter | ○ |
| **Nextcloud Deck am Projekt** | Verbindung der Art Nextcloud anlegen; Projekte → Einstellungen „Nextcloud Deck“ an; am Projekt unter Verbindungen den Stift, Board wählen, speichern; Meilenstein aufklappen, **In Deck öffnen**; dann als Konto ohne Adminrecht; zuletzt die Erweiterung ausschalten | Toast „Mit … verknüpft“; Link ↗ und Knopf öffnen das Board in Deck im neuen Tab (Adresse `/index.php/apps/deck/board/…` auf der echten Nextcloud prüfen); ohne Adminrecht kein Stift; aus: kein Abschnitt, kein Knopf | ○ |
| **Deck: Aufgaben als Karten (echte Nextcloud)** | Projekt mit Board (Zeile oben), zwei Meilensteinen und Aufgaben mit und ohne Meilenstein, eine mit Frist und Beschreibung; Projekte → Einstellungen → *Nextcloud Deck* **Aufgaben mit Karten abgleichen** an (Passwort-Abfrage), **Jetzt abgleichen**; in der WebSuite eine Aufgabe umbenennen, abhaken, in den anderen Meilenstein legen, löschen und aus dem Papierkorb holen; in Deck eine Karte umbenennen und erledigen (Deck ab 1.12) bzw. archivieren (älter), **Jetzt abgleichen**; in Deck eine Karte löschen; die App-Passwort der Verbindung falsch setzen, eine Aufgabe ändern; zuletzt den Schalter aus | je Meilenstein eine Liste mit seinem Namen, „Ohne Meilenstein“; Karten mit Titel, Beschreibung, Frist; jede Änderung in der WebSuite steht nach wenigen Sekunden in Deck (Karte wandert, erledigt, archiviert, kommt zurück), nichts wird in Deck gelöscht; Titel und Erledigt aus Deck stehen an der Aufgabe; gelöschte Karte: Aufgabe bleibt, keine neue Karte; **In Deck öffnen** an der Aufgabe öffnet die Karte (`…/board/{b}/card/{c}`); falsches Passwort: roter Punkt mit „Nextcloud lehnt den Zugang ab …“ im Tooltip, die Seite bleibt schnell, nach dem Korrigieren holt der Zeitplan alles nach; aus: keine Änderung geht mehr nach Deck | ○ |
| **Zeitplan ziehen** | Projekt mit Aufgaben mit Beginn und Frist, Ansicht „Zeitplan“; einen Balken mit der Maus, am Handy (390 px) mit dem Finger ziehen | Balken rastet tageweise, Toast mit neuen Daten, Liste zeigt dieselben Termine; am Handy scrollt die Seite nicht mit | ○ |
| **Bausteine: Thesis für zwei Projekte** | Bausteinart „Marketing-Thesis“ mit Pflichtfrage anlegen; in der Vorlage „Webseite“ **+ Baustein** → „Marketing-Thesis“, speichern; Projekt für einen Kunden aus der Vorlage anlegen, am Meilenstein **Marketing-Thesis ausfüllen**, Bereiche durchgehen, ausfüllen und **Fertig**; dann im Projekt „Local Ads“ desselben Kunden **+ Baustein** → „Marketing-Thesis“ | In der Vorlage entsteht der Meilenstein „Marketing-Thesis“ mit Feld **Baustein**; die Ausfüllseite öffnet sich über den ganzen Bildschirm; „Fertig“ ohne Pflichtantwort: Toast „Noch n Pflichtfragen offen“; danach Toast „Version 1“, **Zurück** führt ins Projekt, dort „Marketing-Thesis vorhanden“ und der Meilenstein abgehakt; in Local Ads steht sofort „Marketing-Thesis vorhanden“, abgehakt; am Handy (390 px) steht der Knopf unter dem Meilenstein | ○ |
| **Bausteine: Art mit Bereichen** | **Neue Bausteinart**, Namen oben eintippen; **Bereich hinzufügen** (unten links), benennen; **Frage hinzufügen**, Art „Liste“, Pflicht; eine Frage per **⋯ → In Bereich verschieben** in einen anderen Bereich; per Ziehen an der Nummer umordnen; Seite neu laden | „gespeichert“ erscheint ohne Knopf; nach dem Neuladen stehen Bereiche, Reihenfolge und Fragen wie zuvor; beim Ausfüllen hat die Liste „Eintrag hinzufügen“; eine ältere Art ohne Bereiche zeigt ihre Fragen unter „Fragen“ | ○ |
| **Bausteine: Bereiche in der Seitenleiste** | Bausteinart mit drei Bereichen öffnen; am Rechner über einen Bereich links fahren → **⋯ → Umbenennen**, neuen Namen, Enter; einen Bereich mit der Maus an eine andere Stelle ziehen; einen Bereich anklicken und **Alt + Pfeil runter**; Rechtsklick → **Bereich entfernen**; Seite neu laden. Am Handy (390 px) in der Reihe oben lange auf einen Bereich tippen | ⋯ erscheint nur beim Überfahren/Fokus; der Name ändert sich in der Zeile, „gespeichert“ ohne Knopf; die Reihenfolge stimmt nach dem Neuladen; Entfernen mit Fragen fragt nach; am Handy öffnet langes Tippen dasselbe Menü (Milchglas), der Bereich öffnet sich dabei nicht | ○ |
| **Bausteine: Recht und aus** | als Konto ohne Recht „Bausteinarten anlegen und ändern“ die Seite Bausteine öffnen; dann als Admin unter Projekte → Einstellungen „Bausteine“ ausschalten | ohne Recht kein „Neue Bausteinart“, Bausteine ausfüllen geht; ausgeschaltet keine Karte, kein Eintrag, kein Knopf an Meilensteinen, kein „+ Baustein“ – nach dem Einschalten alles wieder da | ○ |
| **Aufteilen im verschobenen Projekt** | Ticket am Projekt A in Projekt B verschieben, dann einen Kommentar per „Aufteilen“ in ein neues Ticket nehmen | neues Ticket steht auf der Projektseite von B (Nummer beginnt wie die des alten mit A) | ○ |

## Kunden-Portal

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Einladung und Registrierung** | Test-Organisation, „Einladungslink erstellen“ an eigene Adresse | Mail kommt an, Registrierung nur mit dieser Adresse | ○ |
| **Anmeldung mit Code** | Zugang ohne Passwort, E-Mail eingeben | sechsstelliger Code per Mail, 30 Minuten gültig, nach 5 Fehlversuchen ungültig | ○ |
| **Zweiter Faktor** | im Portal einrichten (Authenticator-App), ab- und wieder anmelden | Code der App wird verlangt, Wiederherstellungscode geht einmal | ○ |
| **Anliegen mit Bild** | im Portal anlegen | Karte in Deck mit Bild, Datei in `/Kunden/<Kunde>/Inbox`, Ticket mit Nummer | ○ |
| **Antwort aus Deck** | Kommentar in Deck | erscheint im Portal, Mail kommt an | ○ |
| **Dokumente** | im CRM eine Datei freigeben | Kunde sieht sie unter Dokumente, Download geht | ○ |
| **Eigene Daten** | im Portal „Eigene Daten“ | ZIP mit Profil, Anliegen, Uploads, ohne interne Notizen | ○ |
| **Zwei Unternehmen** | zweites Unternehmen mit eigener Adresse, Logo, Farbe | Anmeldeseite im eigenen Aussehen, Zugang von A kommt bei B nicht hinein | ○ |
| **Kundenansicht** | im CRM das Auge an einer Organisation | zeigt genau, was der Kunde sieht | ○ |
| **Rechnung als PDF** | mit ERPNext: im Portal eine Rechnung öffnen und herunterladen, dann schnell hintereinander mehr als zehn | PDF kommt aus ERPNext; danach Meldung „Zu viele Rechnungen in kurzer Zeit“, nach einer Minute geht es wieder | ○ |
| **Unbestätigte Adresse** | als Portal-Admin unter Zugänge einen Zugang für eine Adresse anlegen, die das CRM nicht kennt; von dieser Adresse eine Mail ans Support-Postfach; dann im CRM am Kontakt „Adresse bestätigen“; hell/dunkel, 390 und 1280 px | im CRM gelber Punkt am Kontakt (Organisation und Kontaktseite), Tooltip „nicht bestätigt“; die Mail wird ein Ticket ohne Organisation; nach dem Bestätigen Toast, Punkt weg, die nächste Mail landet bei der Organisation | ○ |
| **Gleichzeitige Downloads** | mit Nextcloud-Ordner: zwei große Dateien unter Dokumente gleichzeitig herunterladen (zwei Tabs) | der zweite Download meldet „Gerade laufen zu viele Downloads“; ist der erste fertig, geht er | ○ |
| **Nie in fremden Rahmen (Debian)** | auf einem Server mit `install.sh`: `curl -sI https://<adresse>/kundenportal` und `curl -sI https://<adresse>/` | am Portal `X-Frame-Options: SAMEORIGIN` und `frame-ancestors 'self'`; an `/` keins von beiden (Libre Workspace bettet ein) | ○ |
| **Fragen eines Bausteins im Portal** | Baustein „Marketing-Thesis“ eines Kunden mit Portal-Zugang öffnen, **Im Portal freigeben → Nur diese Fragen**, einen Bereich abwählen, **Freigeben**; als Kunde anmelden, auf der Übersicht **Fragen für Sie** öffnen, eine Antwort tippen, Seite neu laden, **An das Team senden** (erst ohne, dann mit Pflichtantwort); zurück im Team die Glocke und den Baustein; hell/dunkel, 390 und 1280 px | im Team „Im Portal: wartet auf Kunde“; der Kunde sieht nur die freigegebenen Fragen, nichts aus dem abgewählten Bereich, keine Anleitung; „Gespeichert“ ohne Knopf, nach dem Neuladen steht die Antwort; ohne Pflichtantwort Toast „Noch n Pflichtfragen offen“; nach dem Senden Toast, Felder nur lesbar; im Team Glocke „… hat „Marketing-Thesis“ im Portal beantwortet“, Antwort am Baustein, Stand weiter **Entwurf**, „vom Kunden gesendet am …“ mit **Erneut freigeben** | ○ |
| **Fragen: Stand in Liste und CRM, Mail** | mit Mailserver: einen Baustein eines Kunden mit zwei Portal-Zugängen freigeben (einer sieht nur ein anderes Projekt); Projekte → Bausteine und die Organisation im CRM öffnen, über den hohlen Punkt fahren; gleich noch einmal freigeben; als Kunde unter **Konto → Benachrichtigungen** „Neue Fragen für Sie“ ausschalten, senden; im Team neu laden; hell/dunkel, 390 und 1280 px | Toast „… – Mail an n Zugänge“; Mail „Fragen für Sie: Marketing-Thesis“ mit Link auf die Fragen, ohne Fragen und Antworten, nicht an den Zugang mit dem anderen Projekt; die zweite Freigabe schickt keine Mail (Bremse, eine Stunde); Liste und Karte zeigen einen hohlen gelben Punkt, Tooltip „Im Portal: wartet auf Kunde“, nach dem Senden grün „vom Kunden gesendet am …“; abgeschaltet kommt bei der nächsten Freigabe keine Mail an diesen Zugang | ○ |
| **Fragen: Rechte und aus** | Zugang „nur lesen“ und Zugang mit nur einem anderen Projekt anmelden; dann unter CRM → Einstellungen → Kunden-Portal „Bausteine im Portal“ ausschalten, danach unter Projekte → Einstellungen „Bausteine“ | „nur lesen“ sieht die Fragen, kann nichts eintippen und nicht senden; der Zugang mit anderem Projekt sieht keinen Eintrag „Fragen für Sie“; ausgeschaltet verschwinden Eintrag, Karte und „Im Portal freigeben“, nach dem Einschalten ist die Freigabe wieder da | ○ |

## Mail

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Postfach** | Verbindung „Postfach“ mit IMAP/SMTP, „Prüfen“ | grün; Mails erscheinen nach dem nächsten Abruf | ○ |
| **Mail wird Ticket** | Mail von einer Kundenadresse an das Support-Postfach | Ticket an der richtigen Organisation, Absender im Verlauf | ○ |
| **Antwort per Mail** | öffentliche Antwort im Ticket | Mail kommt beim Kunden an, mit Nummer im Betreff, im selben Verlauf | ○ |
| **Fremder Absender** | Mail von einer fremden Adresse mit `[Ticket …]` im Betreff | landet nicht im bestehenden Ticket, sondern neu | ○ |
| **Absender geprüft** | prüfen, ob der Mailserver `Authentication-Results` setzt | Einstellung „Nur geprüfte Absender zuordnen“ wirkt | ○ |
| **Antworten und Zuordnen in Mail** | in Mail eine Unterhaltung öffnen, antworten, über „+“ zuordnen und wieder entfernen; als Administrator ein Postfach bearbeiten und speichern | Toast „gesendet“/„gespeichert“, kein „CSRF check failed“ | ○ |
| **Kennung des Mailservers** | in einer empfangenen Mail die Kennung in `Authentication-Results` ablesen (Text vor dem ersten `;`), am Postfach unter „Kennung des Mailservers“ eintragen; eine Mail mit selbst gesetzter Kopfzeile `Authentication-Results: fremd.example; dmarc=pass header.from=<Kundendomain>` schicken | echte Mails eines Kunden werden weiter zugeordnet; die präparierte Mail hängt an keiner Organisation, kein Ticket mit Organisation | ○ |
| **HTML-Ansicht** | einen Newsletter mit Bildern und Links ans Postfach schicken (oder die Demo-Mail „Newsletter Oktober“ öffnen); hell/dunkel, 390 und 1280 px | Mail sieht aus wie gestaltet, „… Bilder blockiert“ über der Mail; „Bilder laden“ zeigt sie (im Netzwerk-Tab des Browsers keine Anfrage an den Absender); ein Link öffnet einen neuen Tab, Tooltip zeigt das Ziel; Symbol neben der Uhrzeit schaltet auf Text und zurück | ○ |
| **Grenze je Tag** | am Postfach „Grenze je Tag“ auf 1 MB, zwei Mails mit je 1 MB Anhang schicken, „Jetzt abrufen“ | die erste kommt, der Punkt wird rot („Grenze … erreicht“); am nächsten Tag (oder Grenze höher und erneut abrufen) kommt die zweite | ○ |
| **Suche in der Kopfzeile** | im App-Menü nach einem Betreff oder Absender suchen, einmal als Konto ohne „Mails lesen“ | Treffer unter „Mail“ öffnen die Unterhaltung; ohne das Recht keine Treffer | ○ |
| **Zufriedenheit** | Ticket erledigen | Mail mit Bewertungslink, Bewertung erscheint am Ticket | ○ |
| **Fristen neu rechnen** | Tickets → Einstellungen → Fristen ändern und speichern; mit über 500 offenen Tickets (Leistungstest-Daten) noch einmal | wenige: Spalte „Frist“ sofort neu; viele: Toast „in der nächsten Minute“, nach einer Minute neu, unter Einstellungen → Module läuft „Fälligkeiten nach neuen Fristen rechnen“ | ○ |
| **Tickets einer Organisation** | im CRM eine Organisation mit mehr als 50 offenen Tickets öffnen, unter der Karte „Tickets“ auf „Die neuesten 50 …“ | Liste der Tickets nur dieser Organisation, Chip „Organisation: <Name>“ über der Liste; das Kreuz am Chip zeigt wieder alle; ein Konto ohne Zugriff auf die Organisation sieht keine ihrer Tickets | ○ |
| **Karten an der Organisation** | im CRM eine Organisation mit Tickets, Mails, Portal-Zugängen und Dokumenten öffnen, hell und dunkel, Handy und breit | alle Karten gleich: Rand, Innenabstand, Titel in derselben Größe | ○ |

## Suche in der Kopfzeile und Kampagnen

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **KI-Unterhaltungen finden** | im App-Menü nach einem Wort aus dem Titel einer eigenen Unterhaltung suchen; dasselbe mit einem zweiten Konto | Treffer unter „KI“ öffnet die Unterhaltung; das zweite Konto findet sie nicht | ○ |
| **Leistungen finden** | nach dem Namen einer Organisation mit Leistungen und nach einem Produkt suchen; einmal im anderen Unternehmen (Umschalter oben) | Treffer „Leistung“ öffnet die Seite der Leistung, „Produkt“ den Katalog mit offenem Produkt; im anderen Unternehmen keine fremden Leistungen | ○ |
| **Kampagnen finden** | nach einem Teil eines `utm_campaign`-Werts suchen, als Konto mit „Kampagnen: auswerten“ und als Administrator | Treffer „Kampagne“ mit Zahl der Einsendungen öffnet die Einsendungen, schon gefiltert; Administratoren finden auch Formulare, der Klick öffnet das Formular zum Bearbeiten | ○ |
| **Portal-Zugänge finden** | als Administrator nach Name oder E-Mail eines Portal-Zugangs suchen, dann als Konto ohne Administrator | Treffer „Portal-Zugang“ öffnet die Organisation im CRM mit der Karte „Portal“; ohne Administrator keine Treffer | ○ |
| **Umami in den Kampagnen schalten** | Kampagnen → Einstellungen (auch über Einstellungen → Module → Kampagnen), „Besucher aus Umami“ aus- und wieder einschalten; hell/dunkel, 390 und 1280 px | ausgeschaltet: keine Besucher-Spalten in der Übersicht, kein Weg an der Organisation; eingeschaltet wieder da; Konto ohne Administrator sieht nur den Hinweis | ○ |

## KI

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Grenzen und Verbrauch** | KI → Einstellungen: „Anfragen je Konto und Tag“ auf 3, speichern; als Konto mit „KI benutzen“ vier Fragen stellen; als Administrator „Verbrauch“ ansehen, für das Konto 10 eintragen, Feld verlassen; hell/dunkel, 390 und 1280 px | vierte Frage: „Deine Grenze für die KI ist für heute erreicht“; Verbrauch zeigt 3 Anfragen (mit Token, wenn der Dienst sie meldet); nach der eigenen Grenze geht es weiter, Toast „Grenze für … gespeichert“ | ○ |
| **Lange Unterhaltung** | „Verlauf je Antwort“ auf 4 000; eine Unterhaltung mit mehreren langen Fragen (je etwa 1 500 Zeichen) weiterführen | jede Frage bekommt eine Antwort, kein Fehler; die KI kennt die ältesten Nachrichten nicht mehr | ○ |
| **Ziel neben Links** | die KI bitten, einen Markdown-Link `[Ihre Rechnung](https://firma.de@beispiel.org/x)` und einen auf eine Domain mit Umlaut zu schreiben | neben dem Link „(beispiel.org)“ bzw. „(xn--…)“; Überfahren zeigt die ganze Adresse | ○ |

## Nummern

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Nummer an Ticket und Projekt** | ein Ticket und ein Projekt mit Produkt öffnen; hell/dunkel, 390 und 1280 px | Titel nur der Name; darunter neben der Organisation die Nummer mit Strichen (`O13398-P1002-PR8-T3`), grau | ○ |
| **Nummer kopieren** | auf die Nummer klicken, dann in ein Textfeld einfügen; Rechtsklick auf die Nummer | Toast „Nummer … kopiert“, eingefügt wird die Form ohne Striche (`O13398P1002PR8T3`); das Kontextmenü zeigt „Nummer kopieren“ | ○ |
| **Listen** | Tickets und Projekte | Nummer als kleine Spalte „Nr.“ hinter der Organisation; ein Klick auf die Zeile öffnet weiter das Ticket | ○ |
| **Suchen mit Strichen** | in der Ticket-Liste und im App-Menü `O13398-P1002-PR8-T2` und `O13398P1002PR8T2` suchen | beide finden das Ticket; im App-Menü steht die Nummer mit Strichen | ○ |
| **Kunden-Portal** | als Kunde ein Anliegen und ein Projekt öffnen | Nummer klein mit Strichen; Mails an den Kunden tragen weiter die Form ohne Striche | ○ |
| **Glocke** | ein Ticket einem anderen Konto zuteilen, dort die Glocke öffnen | die Meldung nennt die Nummer mit Strichen | ○ |

## CRM

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Sicherung mit Erweiterungen** | auf einer Kopie der Beta mit NocoDB: Einstellungen → Sicherung exportieren, in eine frische Installation als Administrator einspielen | Anrufarten ohne doppelte „Kaltakquise“, unter „Aus NocoDB“ an der Organisation dieselben Datensätze; in der Datei kein NocoDB-Token; der nächste Abgleich ändert nichts Unerwartetes | ○ |
| **Erweiterungen abschalten** | Einstellungen → Module → CRM: „Frappe CRM“ und „Handy-Liste“ aus, eine Organisation umbenennen, `/crm/handy` öffnen | keine Änderung in Frappe CRM, Aufgabe „Frappe CRM“ nicht mehr unter Einstellungen → Module; Handy-Liste nicht in der Seitenleiste, die Adresse zeigt „ausgeschaltet“ | ○ |

## Webseiten

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Demo-Daten** | auf der Demo-Instanz Demo-Daten erzeugen, Webseiten öffnen, eine halbe Stunde warten | sechs Seiten in allen Zuständen mit Verlauf und Besuchern; nach der Prüfung nach Zeitplan unverändert (nicht alle „nicht erreichbar“) | ○ |
| **Suche in der Kopfzeile** | nach einem Teil von Name oder Adresse einer Seite suchen, einmal als Konto ohne Freigabe für die Webseiten | Treffer unter „Webseiten“ öffnen die Detailseite; ohne Freigabe keine Treffer | ○ |
| **Sicherung auf neuem Server** | Sicherung exportieren, auf einer frischen Installation als Administrator einspielen | Seiten, Verlauf der Erreichbarkeit und Besucherkurve sind da; in der Datei kein Anwendungspasswort; nach dem Anlegen der Verbindungen prüft „Jetzt prüfen“ wieder mit Plugin | ○ |

## Geräte

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **Skript am Handy** | über HTTPS am echten Handy: Textmodus, Audio-Üben, Teleprompter | Mikrofon und Kamera werden freigegeben, Aufnahme lädt hoch | ○ |
| **Portal am Handy** | Anmeldung, Anliegen, Dokumente am Telefon | bedienbar, nichts abgeschnitten | ○ |
| **Tastatur und Bildschirmleser** | eine Runde mit VoiceOver durch CRM, Tickets, Einstellungen | Fokus sichtbar, Dialoge geben den Fokus zurück, Meldungen werden vorgelesen | ○ |

## Fremdsysteme

| Punkt | Wie | Erwartet | Stand |
|---|---|---|---|
| **ERPNext je Unternehmen** | Buchhaltung → Einstellungen → Unternehmen, Company zuordnen | Rechnungen je Unternehmen, im Portal nur die eigene Company | ○ |
| **Frappe-Automationen** | Auslöser „Sales Invoice · gebucht“ einrichten, Rechnung buchen | Ereignis kommt an, Signatur wird geprüft | ○ |
| **Insights** | Diagramm in Insights freigeben, in KPI einschalten | Diagramm erscheint, CSV nur mit Exportrecht | ○ |
| **Nextcloud** | `nextcloud_probe` gegen den echten Dienstbenutzer | „bereit für den Echtbetrieb: ja“ | ○ |
| **Gespräche mit Video** | Aufnahme an ein Gespräch einer Organisation mit Nextcloud-Ordner | Datei in `Gespräche/<Datum Art>/`, abspielbar | ○ |
| **MCP-Verbindung** | einen echten MCP-Server (z. B. MCPJungle) anlegen, Werkzeuge freigeben | Werkzeuge im KI-Chat; ändernde nur nach Bestätigung | ○ |
| **Werkzeuge zweier Verbindungen** | zwei MCP-Verbindungen im Chat wählen, eine Frage, die erst die eine, dann die andere braucht | der erste Aufruf läuft, der an die zweite Verbindung danach wartet auf „Ausführen“ | ○ |
| **Community-Quelle** | einen Katalog oder ein Git-Repository mit einem Test-Modul hinterlegen | Modul als „Community“ installierbar, Update vom nächsten Tag | ○ |
| **NocoDB-Übernahme** | Übernahme auf einer Kopie mit `--probe` | Zahlen stimmen, keine Fehler | ○ |

## Noch offen in der Entwicklung (kein Handtest)

- Migrationen auf PostgreSQL von jeder Beta-Fassung aus (braucht Docker auf dem Mac).
- Mail → Ticket → Antwort mit Mailpit als automatischer Test (braucht Docker).
- CRM 0.9 (Lead-Modell entfernen): vorher Probe mit einer Kopie der Beta-Daten.
