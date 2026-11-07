# Die fünf Schichten

![Die fünf Schichten](diagrams/1-schichten.drawio.svg)

Fünf Bänder, von dem, was der Benutzer anfasst, bis zu dem, was auf der Platte
liegt. Zwei davon sind senkrecht geteilt — und das ist die wichtigste Aussage des
Bildes: **die Modulgrenze ist eine Seite, keine Höhe.** Eine Modulseite spricht die
Datenschicht direkt an; sie reicht nicht durch die Schale hindurch. Wer die Grenze
als Stockwerk zeichnet, sucht später eine Vermittlungsschicht, die es nicht gibt
und nicht geben soll.

Jedes Band hat einen Zweck und eine Regel. Die Regeln sind der eigentliche Inhalt:

| Band | Hier gehört nie hin |
|---|---|
| **Mensch und Gerät** | Etwas, das auch woanders gelten muss. Ans Konto, wenn der Wert überall dasselbe bedeutet; aufs Gerät, wenn er nur hier etwas benennt. „Dunkel" heisst überall dunkel; die Kennung eines Mikrofons ist auf einem anderen Rechner nicht ungenau, sondern bedeutungslos. |
| **Das Fenster** | Eine Entscheidung darüber, wem etwas gehört. Was hier geprüft wird, ist Bequemlichkeit, nicht Sicherheit — eine ausgegraute Schaltfläche ist eine Höflichkeit, die Mauer steht weiter unten. |
| **Die eine Leitung** | Ein zweiter Weg. Kein Modul mit eigenem Kanal, keine Datei an der Prüfung vorbei, kein Schlüssel im Browser. |
| **Die Plattform** | Links keine Fachlichkeit. Die Datenschicht darf kein einziges Modell kennen, sonst ist sie nicht modulneutral, sondern nur zufällig gerade passend. |
| **Der Bestand** | Keine Zeile ohne Eigentümer — und keine Datei ohne eine Zeile, die sie kennt. Die zweite Hälfte galt bis 0.7 nicht: beim Löschen eines Skripts blieben die Dateien liegen. Seitdem geht jede Datei mit ihrer Zeile, und `cleanup_media` findet, was vorher liegenblieb. |

Quer durch das dritte Band läuft ein gestrichelter Streifen: der **Vorbau**, den es
noch nicht gibt. Er ist nicht nur ein Sicherheitsposten. Ohne HTTPS gibt kein
Browser Mikrofon oder Kamera frei — derselbe fehlende Posten ist damit der Riegel
vor Video, vor dem Handy und vor allem, was unterwegs funktionieren soll.

## Die eine Regel

Es gibt genau **eine** Zugriffsregel, und sie heisst Eigentum. Jede fachliche Zeile
trägt eine Kennung, einen Eigentümer und einen Zeitpunkt. Jede Abfrage fängt bei
„deinen Zeilen" an, **bevor** irgendein Filter angesehen wird. Was der Browser über
Eigentum behauptet, wird beim Lesen übersprungen und beim Schreiben überschrieben:
Fälschen bringt nichts, nicht weil es erkannt wird, sondern weil es ignoriert wird.
Eigentum ist nicht übertragbar.

Diese eine Regel ersetzt die fünfundvierzig Einzelregeln, die dieselbe Anwendung in
ihrer Cloud-Zeit brauchte. Sie ist über jedes Modell parametrisiert geprüft — wer
ein neues Modell anlegt, erbt die Prüfung mit.

**Seit dem CRM gibt es eine zweite: gemeinsam.** Eine Tabelle, die ihr Modul mit
`scope="shared"` anmeldet, sieht jedes angemeldete Konto ganz — die Leads ruft ein Team
gemeinsam an. Die Anmeldung bleibt die Schranke; `user` heisst dort „angelegt von“ und
wird gesetzt, aber nicht gefiltert. Welche Regel gilt, entscheidet das Modul je Tabelle,
nicht der Browser. Ein Fremdschlüssel auf eine Zeile, die einem anderen Konto gehört,
wird abgelehnt — auch aus einer gemeinsamen Tabelle heraus.
