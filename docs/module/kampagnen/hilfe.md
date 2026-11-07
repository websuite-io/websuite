# So geht’s: Kampagnen

Die Anleitung für alle, die wissen wollen, **woher die Anfragen kommen** – und für Administratoren, die
die Formulare der Webseite anbinden. Das „?“ oben rechts führt von jeder Seite der Kampagnen an die
passende Stelle hier.

Die Kampagnen nehmen die Einsendungen der Formulare auf der Webseite (OpnForm) entgegen, legen daraus
Organisation und Kontakt im CRM an und merken sich, über welche Kampagne die Anfrage kam.

## Welche Kampagne bringt Anfragen?

Die **Übersicht** zeigt je Kampagne:

- **Besucher** – Besuche auf den eigenen Seiten mit dieser Kampagne (nur mit der Erweiterung
  **Besucher aus Umami** und einer Seite, die im Modul Webseiten mit Umami verbunden ist).
- **Leads** – Organisationen, deren erste Anfrage im Zeitraum über diese Kampagne kam; zwei Personen
  derselben Firma zählen einmal.
- **Besucher → Lead**, **Termine**, **Kunden** und **Lead → Kunde** – was aus diesen Organisationen bis
  heute wurde.

Oben wählen Sie **Gruppieren nach** (**Je Kampagne** oder **Je Quelle**, etwa Facebook oder Google) und
den **Zeitraum** (letzte 7, 30, 90 oder 365 Tage). Ein Klick auf eine Zeile öffnet die Einsendungen
dieser Kampagne.

Übersicht und Einsendungen sehen Sie mit dem Recht **Kampagnen: auswerten**; ein Administrator vergibt
es unter **Einstellungen → Organisation → Gruppen und Rechte**.

## Einsendungen

Unter **Einsendungen** steht jede Anfrage aus einem Formular: wann, wer (Kontakt und Organisation),
**Quelle**, **Medium**, **Kampagne**, **Anzeige** und **Formular**. Steht **erneut** am Kontakt, hatte er
schon einmal geschrieben.

Suchen Sie nach Quelle, Kampagne, Formular oder Organisation, filtern und sortieren Sie wie in jeder
Liste. Ein Klick auf eine Zeile öffnet die Organisation im CRM.

## Herkunft im CRM

An der Organisation im CRM steht die Karte **Herkunft**: der **Erste Kontakt** mit Quelle, Medium,
Kampagne, Anzeige, Formular und Seite, darunter jede **Weitere Anfrage** mit der Person, die schrieb.

In der Liste der Organisationen gibt es die Spalten und Filter **Kampagne** und **Medium** – immer die
des ersten Kontakts.

Mit der Erweiterung **Besucher aus Umami** steht darunter der **Weg über die Seiten**: jeder Besuch auf
den eigenen Seiten vor und nach der Anfrage, mit Quellen und Kampagnen, **Erster Besuch**, **Letzter
Besuch** und **Umfang**. Die Daten sind bis zu einer Stunde alt; **Neu aus Umami holen** lädt sie frisch.

## Ein Formular anbinden

Unter **Formulare** (nur Administratoren):

1. **Formular anlegen**, einen **Name**n geben und speichern. Wenn Sie für mehrere Unternehmen arbeiten:
   das Unternehmen wählen, in dem die Anfragen landen sollen.
2. Mit dem Symbol **Webhook-Adresse kopieren** die Adresse holen.
3. In OpnForm beim Formular unter **Integrationen → Webhook** die Adresse eintragen.
4. Optional in OpnForm ein Geheimnis setzen und dasselbe hier unter **Geheimnis aus OpnForm** eintragen
   (Symbol **Formular bearbeiten**) – dann nimmt die Adresse nur noch signierte Einsendungen an.

Der Punkt vor dem Formular zeigt den Stand: grün – zuletzt etwas eingegangen (wann, sagt der Tooltip),
rot – die letzte Einsendung ging schief (der Tooltip sagt warum), grau – noch nichts eingegangen.

**Felder zuordnen:** Vorname, Nachname, E-Mail, Telefon, Firma, Position und Nachricht erkennt die
WebSuite am Feldnamen. Heißt ein Feld anders (etwa „Betrieb“ statt „Firma“), tragen Sie unter **Felder
zuordnen** den Feldnamen aus OpnForm ein. **Quelle am Lead** steht an der Organisation, wenn die
Einsendung keine Kampagne mitbringt; leer gilt der Name des Formulars.

**Kampagne mitschicken:** Neuere OpnForm-Fassungen erfassen die Kampagne (UTM) selbst. Sonst legen Sie
im Formular versteckte Felder `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `utm_term`,
`gclid`, `fbclid` und `li_fat_id` an; das Plugin „WebSuite für WordPress“ füllt sie (siehe
[Webseiten](../webseiten/hilfe.md)).

## Neue Adresse oder löschen

- **Neue Adresse erzeugen** (Schlüssel-Symbol): Die bisherige Adresse nimmt danach nichts mehr an –
  sinnvoll, wenn sie in falsche Hände geraten ist. Die neue müssen Sie in OpnForm eintragen.
- **Löschen** (Papierkorb): Das Formular nimmt nichts mehr an. Organisationen, Kontakte und ihre Herkunft
  bleiben.

## Einstellungen

Unter **Kampagnen → Einstellungen** (Administratoren) schalten Sie die **Erweiterungen** der Kampagnen ein
und aus – heute **Besucher aus Umami**: die Spalte **Besucher** in der Übersicht und der Weg einer
Organisation über die eigenen Seiten. Dorthin führt auch **Einstellungen → Module**.

## Suche oben in der Kopfzeile

Die Suche im App-Menü findet **Kampagnen** nach ihrem Namen (UTM-Wert `utm_campaign`, mit dem Recht
**Kampagnen: auswerten**); ein Klick öffnet die Einsendungen dieser Kampagne. Administratoren finden dort
auch **Formulare** nach Namen; ein Klick öffnet das Formular zum Bearbeiten.
