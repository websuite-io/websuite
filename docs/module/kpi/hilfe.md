# So geht’s: KPI

Die Anleitung für alle, die in **KPI** Auswertungen anlegen und lesen. Das „?“ oben rechts führt von
jeder Seite von KPI an die passende Stelle hier.

KPI rechnet über alles, was in der WebSuite geschieht – angelegte Organisationen, beantwortete Tickets,
Ausfälle, gescheiterte Aufgaben. Zusammengeklickt, nicht programmiert.

## Eine Auswertung anlegen

1. In der Seitenleiste **Neue Auswertung** wählen.
2. Oben die Art wählen: **Zeitreihe**, **Trichter**, **Liegezeit**, **Häufigkeit** oder **Liste**.
3. **Zeitraum** wählen (letzte 1, 7, 30, 90 oder 365 Tage) und unter **Was** die Ereignisse, um die es
   geht.
4. Das Ergebnis steht sofort darüber und rechnet bei jeder Änderung neu.
5. Unten einen **Name** eintragen und **Speichern**.

Die gespeicherten Auswertungen stehen in der Seitenleiste unter **Auswertungen**; KPI öffnet beim Start
die erste davon. Steht im Ereignisspeicher noch nichts, sagt die Seite das – sobald in der WebSuite etwas
geschieht, erscheint es.

## Mit einer Vorlage beginnen

Bei einer neuen Auswertung steht oben **Mit einer Vorlage beginnen**. Ein Klick übernimmt eine fertige
Auswertung mit Namen; danach ändern Sie sie wie jede andere und speichern sie. Angeboten wird nur, was zu
eingeschalteten Modulen gehört, die Sie sehen dürfen:

- **Vertriebstrichter** (CRM): Lead → Quali-Call → Mehrwert-Call → Closing-Call → Kunde.
- **Erste Antwort auf Tickets** und **Zeit bis zur Lösung eines Tickets** (Tickets).
- **Zufriedenheit mit Tickets (Sterne im Schnitt)** (Tickets mit der Erweiterung Zufriedenheit).
- **Ausfälle der Apps** (Libre Workspace) und **Ausfälle der Webseiten** (Webseiten).
- **Aufgaben, die scheitern** (immer).

## Was die Arten rechnen

- **Zeitreihe:** Anzahl, Summe oder Schnitt über die Zeit, **Je** Stunde, Tag, Woche oder Monat. Unter
  **Kennzahl** gibt es auch kleinster und größter Wert und Anzahl verschiedener – dann unter **von** das
  Feld wählen. Das Symbol oben rechts am Ergebnis wechselt zwischen **Als Tabelle** und **Als
  Diagramm**.
- **Trichter:** wie viele Vorgänge von Schritt zu Schritt kommen. Mit **Schritt** eine Stufe anfügen, je
  Stufe eine **Bezeichnung**; **Zeitfenster je Vorgang (Tage)** sagt, wie lange ein Vorgang dafür Zeit
  hat. Das Ergebnis zeigt je Stufe den Anteil vom Anfang und vom Schritt davor.
- **Liegezeit:** wie lange es von **Von** bis **Bis** dauert – Median, Schnitt, 90 % unter, Längste,
  dazu wie viele abgeschlossen und wie viele noch offen sind.
- **Häufigkeit:** wie oft dasselbe je Vorgang vorkommt, mit den häufigsten.
- **Liste:** die Ereignisse selbst – wann, welche Art, Bezug und Eigenschaften.

Ein „Vorgang“ ist, worauf sich die Ereignisse beziehen (**Vorgang erkennen an** → **Bezug des
Ereignisses**), etwa dieselbe Organisation oder dasselbe Ticket.

## Filtern und aufteilen

- **Nur wenn:** mit **Bedingung** eine Regel anfügen – Feld, dann **ist**, **ist nicht**, **enthält**,
  **größer als**, **kleiner als** oder **ist gesetzt**. So zählen etwa nur Ausfälle einer bestimmten App.
- **Aufteilen nach** (Zeitreihe): nach **Art** oder **Quelle**; nach **Unternehmen**, wenn Sie mehrere
  sehen; nach **Person** nur mit dem Recht **KPI nach Personen** – ohne das sehen Sie Ergebnisse nur
  zusammengefasst.

Gerechnet wird nur über Ereignisse der Module, die Sie sehen, und der Unternehmen, die gerade gewählt
sind. Sind es mehr als 200.000 Ereignisse, sagt die Seite das – dann den Zeitraum kürzer wählen.

## Speichern, teilen, löschen

- **Für alle mit Zugang sichtbar** (ab Werk an): Die Auswertung sehen alle, die KPI öffnen dürfen. Aus,
  sehen nur Sie sie.
- Ändern und speichern darf, wer sie angelegt hat, oder ein Administrator.
- **Auswertung löschen** (Papierkorb-Symbol oben): Sie verschwindet für alle, auch aus den Widgets auf dem
  Dashboard.

## Auf das Dashboard legen

Auf dem Dashboard **Widget hinzufügen** und **Auswertung** wählen; in den Einstellungen des Widgets die
gespeicherte Auswertung aussuchen. Ein Klick auf das Widget öffnet sie in KPI.

## Diagramme aus Frappe Insights

Ist die Erweiterung **Frappe Insights** an, steht in der Seitenleiste ein Abschnitt **Frappe
Insights**:

- **Alle Diagramme** zeigt die freigegebenen Diagramme, darunter je Dashboard aus Insights eine eigene
  Seite.
- Am Diagramm öffnet **In Insights öffnen** das Original; **Als CSV herunterladen** gibt es mit dem Recht
  „Daten exportieren“.
- Auf dem Dashboard gibt es die Widgets **Insights-Diagramm** und **Insights-Kennzahl**.

Sehen Sie dort nichts, hat ein Administrator noch kein Diagramm freigegeben.

## Einrichten

Unter **KPI → Einstellungen** (Administratoren):

- **Erweiterungen:** Frappe Insights ein- und ausschalten.
- **Diagramme aus Insights:** je Diagramm ein Schalter. Zur Wahl stehen nur Diagramme, die in Insights für
  alle freigegeben sind; was hier an ist, sieht jeder, der KPI öffnen darf. Fehlt die Verbindung, führt
  **Frappe einrichten** dorthin.
- **Warnungen aus Insights:** In Insights eine Warnung mit Kanal „Webhook“ anlegen und dort **Adresse**
  und **Kopfzeile Authorization** eintragen (Symbol **Kopieren**). Jede Warnung wird ein Ereignis für
  Automationen und Benachrichtigungen. **Geheimnis erneuern** macht das alte ungültig – dann in Insights
  das neue eintragen.

Wer KPI öffnen darf, legt ein Administrator unter **Einstellungen → Module** mit **Freigabe für Gruppen**
fest – ab Werk nur Administratoren. Das Recht **KPI nach Personen** vergibt er unter **Einstellungen →
Organisation → Gruppen und Rechte**.
