# Modul und Plattform

![Modul und Plattform](diagrams/4-modul-und-plattform.drawio.svg)

Fünf Steckplätze. Links hält die Plattform sie, rechts bringt das Modul den Stecker
— und die Richtung ist immer dieselbe: **das Modul meldet sich an, die Plattform
sucht nicht.**

1. **Anmeldung und Navigation.** Das Modul liefert Kennung, Name, Symbol, Pfad,
   Reihenfolge und Unterpunkte. Mehr liest die Navigation nicht — deshalb sieht sie
   auch nicht, ob dahinter eine gebaute Seite oder ein geladenes Bündel sitzt.
2. **Tabellen.** Je Tabelle eine Beschreibung: welche Spalten es gibt, welche nur
   lesbar sind, welche festgesetzt, wie das Eigentum läuft. Dafür gibt es Lesen,
   Schreiben, Filtern und Sortieren mit Eigentumsprüfung, ohne eine Zeile dafür.
3. **Einstellungen.** Eine eigene Zeile je Benutzer und Modul, ein Reiter, Entwurf
   gegen Gespeichert, gemeinsames Speichern in einer Transaktion. Das Modul meldet
   seine Felder, ihre Vorgaben und Abschnitte samt Reiter an; die Plattform rechnet
   damit, ohne ein einziges Feld zu kennen.
4. **Sicherung.** Das Modul sagt, was hinein soll, welche Dateien dazugehören, wie
   geleert und wie zurückgelesen wird, und wie viele Bytes seine Dateien belegen; den
   Rahmen hält die Plattform. Beim Einlesen gilt dieselbe Regel wie überall: nur eigene
   Zeilen.
5. **Aussehen.** Das Modul liefert nichts und erbt alles. Wer nur die benannten
   Farben benutzt, bekommt Design, Helligkeit und Akzentfarbe ohne eine Zeile
   Absprache.

Alle fünf Steckplätze tragen. Bis 0.7 wackelten zwei — die Einstellungen standen im
Core, der Import fragte nicht nach dem Eigentümer —, und dass sie **an Steckplätzen**
sassen und nicht in einem Anhang, war der Punkt des Bildes: so sah man, wo es fehlte.

Dazu drei Regeln an der Grenze: **Module importieren einander nie** — ein Modul, das
von einem anderen erbt, lässt sich nicht mehr deinstallieren. **Keine
Fremdschlüssel über die Grenze** — lose Verweise zeigen beim Deinstallieren ins
Leere, statt zu brechen. **Der Pfad ist das Gelenk** — eingebaut unter eigenem Pfad,
geladen unter gemeinsamem Vorsatz, und die Navigation sieht den Unterschied nicht.
