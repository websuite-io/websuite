# Gespräch üben

`/scripts/<id>/conversation` — der Reiter **Gespräch** auf der Skriptseite, nur bei
Telefonskripten.

Das System spielt den Kunden. Es wählt eine **Variante** des Gesprächs, sagt an jeder Gabel
die Antwort des Kunden und lässt dich deinen Teil sprechen. So kommt auch der Weg dran, den
man von selbst nie anklicken würde — „Nein, das macht unsere Agentur", dann Skala-Technik,
dann Ende-Pattern.

## Varianten

Ein Skript mit Verzweigungen ist nicht ein Gespräch, sondern viele. Alle Wege aufzuzählen
geht nicht: Schon das Kaltakquise-Skript für Entscheider mit 27 Abschnitten hat über 500,
weil sich jede Gabel mit jeder späteren multipliziert. Geübt werden muss aber nicht jede
Kombination, sondern jede **Antwort** des Kunden.

**Wie viele Verläufe es gibt,** zählt `countVariants` – nach der Regel unten (kein Abschnitt
zweimal, Übergabe ist ein Ende, ein Weg, der nur zurück in eine Schleife führt, zählt nicht;
mehrere Antworten zwischen denselben zwei Abschnitten zählen einzeln). Gezählt, nicht
aufgezählt, bis höchstens 100.000 („über 100.000“). Die Zahl steht auf der Skript-Übersicht
(Karte „Varianten“, nur bei verzweigten Skripten), oben in der Gesprächsübung und in der
Legende des Baum-Editors, dort live beim Verbinden und Löschen. Das Entscheider-Skript hat
746 Verläufe.

Die Übungs-Varianten sind deshalb eine kleine Menge von Wegen, die zusammen jede Antwort an jeder
Gabel mindestens einmal enthalten — beim Entscheider-Skript 19 Wege für 33 Antworten:

1. Die erste Variante folgt immer der **ersten Antwort** an jeder Gabel — dem Weg, den der
   Autor als den üblichen nach oben gestellt hat.
2. Für jede noch fehlende Antwort: auf kürzestem Weg zu ihrer Gabel, durch die Antwort, und
   auf kürzestem Weg zu einem Ende.

Ein Abschnitt kommt in einer Variante höchstens einmal vor; Schleifen („Doch, schon" zurück
zur Rückfrage) werden abgeschnitten, nicht verfolgt. Eine Übergabe in ein anderes Skript ist
ein Ende. Ein Skript ohne Gabeln hat genau eine Variante.

**Als nächstes** kommt die erste Variante der Liste, die noch nie geübte Antworten enthält —
man beginnt also mit dem üblichen Weg und geht die Liste der Reihe nach durch. Sind alle
geübt, die am seltensten geübte, bei Gleichstand die am längsten nicht geübte — nie dieselbe
zweimal hintereinander. Vorhersehbar mit Absicht: So geht man das Skript durch, statt dass
der Zufall dieselbe zweimal zieht.

Der **Fortschritt** zählt Antworten, nicht Varianten: „18 von 33 Kundenantworten geübt".
Gezählt wird jede Antwort, die in irgendeinem geübten Durchgang vorkam — auch über einen
Weg, der in der heutigen Liste nicht mehr steht.

Gerechnet wird in [`variants.ts`](../../../modules/scripts/frontend/lib/variants.ts).

## Ablauf

Jeder Schritt hat zwei Takte, damit immer genau **ein** Hauptknopf da ist; Enter und
Leertaste drücken ihn:

| Takt | Was passiert | Hauptknopf |
|---|---|---|
| Der Kunde antwortet | Die Antwort wird vorgelesen und erscheint als Sprechblase links | „Verstanden – ich bin dran" |
| Du bist dran | Dein Abschnitt erscheint rechts, mit Ziel und Text | „Gesagt – weiter" |

Antworten, die keiner ausspricht (`weiter`, leere Beschriftung), werden übersprungen. Am Ende
zählt der Durchgang (der Stand „x von 100" steht in der Abschlusskarte, nicht als Meldung,
die am Handy den Knopf verdecken würde), und es geht weiter mit **Nächste Variante**, **Diese nochmal** oder
zurück zur Übersicht.

Drei Einstellungen, im Browser gemerkt:

| Einstellung | Vorgabe | Wirkung |
|---|---|---|
| Kunde spricht | an | Die Antworten werden vorgelesen ([`speak.ts`](../../../modules/scripts/frontend/lib/speak.ts)). Ohne deutsche Stimme im Browser abgeschaltet. |
| Antwort nur hören | an | Der Text der Antwort erscheint erst, wenn du dran bist — wie am Telefon. Geht nur mit Stimme. |
| Meinen Text verdecken | aus | Dein Abschnitt ist verschwommen, bis du „Text zeigen" drückst. |

## Was eine gute Antwort im Skript ist

Die Stimme liest die **Beschriftung des Zweigs** vor. Eine Beschriftung wie
„Entscheider gibt E-Mail-Adresse" klingt vorgelesen falsch; „Ja, schicken Sie's mir gern"
klingt wie ein Kunde. Für die Gesprächsübung lohnt es sich also, die Antworten als Sätze zu
schreiben, die der Kunde sagt.

## Gespeichert

Ein Durchgang ist eine Zeile in `script_runs` mit `channel = "talk"` und in `variant` dem
Weg: die Kennung des ersten Abschnitts und die der Antworten, mit `>` verbunden. Er zählt im
Zähler „x von 100" mit. Die Spalte steht in der Sicherung. Werden die Zweige beim Import
einer neuen Fassung neu angelegt, bekommen sie neue Kennungen — dann gelten ihre Antworten
wieder als ungeübt.
