# Wo kommt Neues hin

![Wo kommt Neues hin](diagrams/5-wo-kommt-neues-hin.drawio.svg)

Acht Fälle, aufsteigend nach Aufwand — und zum Glück zugleich absteigend nach
Häufigkeit. Jeder Fall hat drei Dinge zu tun, eine Zeile „geschenkt" und eine Zeile
„Falle". Wer die ersten drei kennt, deckt den Alltag ab.

Drei davon verdienen hier einen Satz mehr:

**B · Ein neues Feld** ist die häufigste Änderung überhaupt und hat die einzige
*stille* Falle im ganzen Katalog: den Sicherungsbeitrag zu ergänzen. Alle anderen
Fehler fallen beim Ausprobieren auf. Dieser fällt beim Wiederherstellen auf, Monate
später — und dann ist das Feld in jeder vorhandenen Sicherung leer.

**D · Eine neue Einstellung** fängt mit einer Frage an: gehört der Wert allen, dem
Modul oder dem Gerät? Gehört er dem Modul, kommt er in dessen Beschreibung — mit
Vorgabe, mit Rückfall und in einem Abschnitt —, und der Reiter des Moduls zeichnet ihn.
Die Plattform muss dafür nicht angefasst werden. Bis zum Umbau nach dem White Paper war
das der Fall, bei dem die Theorie nicht hielt: die Felder des Moduls standen im Core.

**G · Ein zweites eingebautes Modul** ist der Fall, für den der ganze Umbau gemacht
wurde: es muss **keine einzige Plattformdatei angefasst werden**. Ein Ordner unter
`modules/`, eine Beschreibung, ein Eintrag im Produkt — mehr nicht. Der Umzug, der
davor lag, ist erledigt: die Fachlichkeit von „Skript üben" lag in rund sechzig
Dateien der Plattformordner und steht jetzt im Modul. Dass es so bleibt, prüft der
Build: ein Import aus dem Core ins Modul lässt ihn scheitern.
