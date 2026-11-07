# So geht’s: Automationen

Die Anleitung für Administratoren, die wiederkehrende Arbeit automatisch erledigen lassen: eine
Mail ans Team, wenn ein Lead gewonnen ist, eine Notiz, wenn sich lange niemand gemeldet hat. Das
„?“ oben rechts führt von jeder Seite der Automationen an die passende Stelle hier.

Es gibt zwei Arten:

- **Vorlagen** – fertige Automationen, die in einem Programm wie **n8n** oder **Activepieces**
  laufen. Die WebSuite spielt sie dort ein; bearbeitet werden sie im Programm.
- **Regeln** – einfache Automationen, die Sie hier als Formular anlegen, ganz ohne Programm.

Bei Schritten, die etwas einschalten oder anlegen, fragt die WebSuite unter Umständen noch einmal
nach Ihrem Passwort.

## Eine Vorlage hinzufügen

1. **Automationen** öffnen. Unten unter **Vorlagen** stehen die Vorlagen, die zu Ihren Modulen
   passen – je mit Modul und Programm.
2. Das **i** an der Vorlage sagt, wann sie startet und was im Programm noch einzutragen ist (etwa
   der Mail-Zugang).
3. **Hinzufügen** wählen. Die Vorlage steht danach oben unter **Hinzugefügt** und ist eingeschaltet.

Ist der Knopf grau oder steht oben „… ist noch nicht verbunden“, fehlt die Verbindung zum Programm:
**Verbinden** führt zu den [Einstellungen](#einrichten).

**Hinzugefügt, aber noch aus:** Fehlt im Programm noch ein Zugang (meist der für Mails), bleibt die
Automation aus, und die Meldung sagt es. Den Zugang im Programm eintragen, dann hier einschalten.

## Was gerade läuft

Unter **Hinzugefügt** zeigt der Punkt vor jeder Automation den Stand – mit der Maus darauf steht er
als Text:

- **grün** – eingeschaltet, zuletzt ohne Fehler,
- **gelb** – das Programm schaltet sie noch nicht ein; der Grund steht im Text (meist fehlt dort
  ein Zugang),
- **rot** – der letzte Lauf oder die Zustellung ist gescheitert,
- **grau** – ausgeschaltet, oder die Erweiterung des Programms ist aus.

Rechts an jeder Automation:

- der Schalter **Eingeschaltet** – ein- und ausschalten, im Programm und hier zugleich,
- **Läufe** – die letzten Läufe aus dem Programm, mit Zeit und Ergebnis; **In n8n öffnen** (bzw.
  Activepieces) zeigt einen Lauf dort im Einzelnen,
- **In n8n bearbeiten** (bzw. Activepieces) – öffnet die Automation im Programm. Was Sie dort
  ändern, bleibt.
- **Entfernen** – löscht sie auch im Programm, samt Ihren Änderungen dort.

## Auf eine neue Version aktualisieren

Gibt es eine neue Fassung einer Vorlage, steht an der Automation der Knopf
**Auf Version … aktualisieren**.

- **Im Programm nicht geändert:** die Automation wird ersetzt; eingetragene Zugänge bleiben.
- **Im Programm geändert:** die neue Fassung kommt daneben und läuft, die alte bleibt
  ausgeschaltet als „(alte Fassung)“ stehen. Nichts von Ihren Änderungen geht verloren – übernehmen
  Sie sie bei Bedarf von Hand.

## Eigene Regeln

Eine Regel ist ein „Wenn – Falls – Dann“. Unter **Regeln** auf **Regel anlegen**:

1. **Name** eintragen.
2. **Wenn:** ein Ereignis wählen (etwa eine neue Organisation im CRM) – oder **Zeitplan** mit
   **Uhrzeit** und **Wochentagen**. Eine Regel nach Zeitplan läuft einmal am Tag.
3. **Falls** (wahlweise): mit **Bedingung** eine Bedingung auf ein Feld des Ereignisses – *ist*,
   *ist nicht*, *enthält*, *ist leer*, *ist nicht leer*. Alle Bedingungen müssen gelten; ohne läuft
   die Regel bei jedem Ereignis.
4. **Dann:** **Mail senden** (An, Betreff, Text), **Webhook aufrufen** (Adresse) oder
   **Aktion eines Moduls** (etwa eine Notiz im CRM eintragen).
5. **Speichern**.

**Platzhalter:** In Texten und Feldern setzen Sie Werte des Ereignisses mit geschweiften Klammern
ein, etwa `{title}`. Welche es gibt, zeigt das **i** neben **Dann**.

Die Regel handelt mit Ihren Rechten. Ändert jemand anderes sie, handelt sie ab dann mit seinen.

## Regeln prüfen und schalten

Rechts an jeder Regel:

- der Schalter **Eingeschaltet**,
- **Jetzt ausführen** – führt die Regel sofort mit Beispieldaten aus. Die Aktion geschieht
  wirklich: die Mail geht hinaus, der Webhook wird aufgerufen.
- **Läufe** – die letzten Läufe mit **erledigt**, **gescheitert** oder **wartet** und dem Grund,
  wenn etwas schiefging,
- **Regel bearbeiten** und **Löschen** (löscht auch die Läufe).

Der Punkt vor der Regel zeigt den letzten Lauf: grün erledigt, rot gescheitert, grau aus oder noch nicht gelaufen.

## In Frappe angelegt

Ist die Erweiterung **Frappe** eingeschaltet, steht auf der Übersicht zusätzlich, was in Frappe
selbst automatisch läuft: Benachrichtigungen, Zuweisungsregeln, Wiederholungen, Zeitpläne,
Workflows und Server-Skripte – mit Stand und letztem Lauf.

- Benachrichtigungen, Zuweisungsregeln, Wiederholungen und Zeitpläne schalten Sie hier mit
  **Eingeschaltet** ein und aus.
- Workflows und Server-Skripte werden in Frappe geschaltet.
- **In Frappe bearbeiten** öffnet den Eintrag dort.

Mit Frappe kommen außerdem Aktionen für Regeln dazu (**Dokument in Frappe anlegen**,
**Feld in Frappe ändern**, **Dokument in Frappe buchen**, **Kommentar in Frappe**) und Vorlagen, die
als Regel laufen – nach dem Hinzufügen stehen sie unter **Regeln** und lassen sich dort anpassen.

## Einrichten

Unter **Einstellungen** in der Seitenleiste (nur für Administratoren):

- **Erweiterungen** – welche Programme mitmachen: n8n, Activepieces, Frappe. Jede lässt sich einzeln
  ein- und ausschalten; ausgeschaltet läuft nichts mehr von ihr.
- **n8n** bzw. **Activepieces** – unter **Verbindung** eine vorhandene wählen oder
  **Neue Verbindung** anlegen (bei n8n mit API-Schlüssel, bei Activepieces mit E-Mail und Passwort
  eines Kontos). Läuft das Programm auf diesem Server, schlägt die Seite es vor: **Einrichten** für ein
  frisch installiertes, **Verbinden** für eines, das schon läuft. **n8n öffnen** bzw.
  **Activepieces öffnen** springt ins Programm.

### Frappe als Auslöser

Damit etwas, das in Frappe geschieht (eine Rechnung wird gebucht, ein Ticket angelegt), eine Regel
oder Vorlage startet:

1. Unter **Frappe als Auslöser** einen **DocType** und ein **Ereignis** wählen (*angelegt*,
   *geändert*, *gebucht*, *storniert*, *gelöscht*).
2. **Auslöser hinzufügen**. Die WebSuite legt dafür in Frappe einen Webhook an; der Punkt davor
   sagt, ob er dort steht.
3. Das Ereignis lässt sich danach unter **Wenn** in einer Regel wählen.

Fehlt die Verbindung zu Frappe, führt **Frappe einrichten** dorthin. Zeigt ein Punkt „fehlt in
Frappe“, holt **Webhooks in Frappe nachziehen** ihn zurück. **Geheimnis erneuern** erzeugt Adresse
und Geheimnis der Webhooks neu und schreibt sie in Frappe um – die alte Adresse gilt danach nicht
mehr.
