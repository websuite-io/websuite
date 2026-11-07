# Skript 0.8 — Gespräch üben

**Status:** ✅ fertig (16. Oktober 2026). Braucht Core 0.7.

| Punkt | Aufwand | Status |
|---|---|---|
| [Das System spielt den Kunden](#das-system-spielt-den-kunden) | 1–2 Tage | ✅ |
| [Gespräch per Spracherkennung](#gespräch-per-spracherkennung) | 1–1,5 Tage | ○ |
| [Was der Kunde sagt, getrennt von der Beschriftung](#was-der-kunde-sagt-getrennt-von-der-beschriftung) | ½–1 Tag | ○ |
| [Baum-Editor lesbar](#baum-editor-lesbar) | 1 Tag | ✅ |
| [Variantenzähler](#variantenzähler) | Stunden | ✅ |
| [Modi als Seitenliste](#modi-als-seitenliste) | Stunden | ✅ |

## Das System spielt den Kunden

✅ **Erledigt:** Neuer Reiter **Gespräch** (`/scripts/<id>/conversation`), nur bei
Telefonskripten. Das System gibt eine Variante des Gesprächs vor, liest an jeder Gabel die
Antwort des Kunden vor, und du sprichst deinen Teil. Die Varianten decken zusammen jede
Antwort ab, statt jede Kombination aufzuzählen; begonnen wird mit dem üblichen Weg, danach
kommt der Reihe nach jede Variante mit noch nie geübten Antworten. `script_runs` hat dafür die Übung `talk` und die Spalte `variant`
(Migration `0013`), in der Sicherung enthalten. Beschrieben unter
[Gespräch üben](../../gespraech.md).

Geprüft mit `variants.test.ts` (Abdeckung, Schleifen, Übergabe, Auswahl der nächsten),
einem API-Test für den Durchgang mit Variante, dem Rundlauf der Sicherung und einem
Durchlauf im Browser mit dem Entscheider-Skript: Import, zwei Varianten bis zum Ende,
verdeckter Text, Handybreite.

**Vorher.** Die Tippübung konnte mit „Einwand anhören" an jeder Gabel eine Antwort
auslosen und vorlesen. Gewürfelt wurde an jeder Gabel neu, und welcher Weg gegangen wurde,
stand nirgends — ob „Agentur, dann Skala, dann Ende" je geübt war, wusste niemand.

**Gefunden beim Bauen.** Das Kaltakquise-Skript für Entscheider hat über 500 vollständige
Wege. „4 von 500 Varianten geübt" wäre kein Ziel, deshalb zählt der Fortschritt
Kundenantworten (33), und die Varianten (19) sind nur so viele, wie es braucht, um jede
einmal zu sagen.

## Modi als Seitenliste

✅ **Erledigt** (17. Oktober 2026) mit der Seitenliste aus
[Core 0.8](../../../../roadmap/v0-8/index.md#seitenliste-wie-in-den-apple-einstellungen):
Übersicht, Textmodus, Audio-Üben, Gespräch, Kette und Bearbeiten stehen ab 1024 px als Liste
links (`ScriptModeNav.svelte`), darunter auf der Übersicht als Liste und auf jedem Modus mit
„‹ Übersicht“. Die Knopfreihe `ScriptModeSwitcher.svelte` ist entfernt; Export, neue Fassung
und Zurück stehen rechts neben dem Titel.

## Variantenzähler

✅ **Erledigt** (16. Oktober 2026): Wie viele Gesprächsverläufe ein Skript hat, steht auf der
Skript-Übersicht (Karte „Varianten“), in der Gesprächsübung und in der Legende des
Baum-Editors – dort live. Gezählt wird mit `countVariants` in `variants.ts`, nach derselben
Regel wie die Übungs-Varianten; Grenze 100.000. Beschrieben unter
[Gespräch üben](../../gespraech.md#varianten). Geprüft mit Tests (u. a. gegen eine
ausgeschriebene Aufzählung des 27-Abschnitte-Skripts: 746) und im Browser (alle drei Stellen
gleich, Löschen einer Antwort senkt die Zahl sofort).

## Baum-Editor lesbar

✅ **Erledigt** (16. Oktober 2026): Der Baum unter „Bearbeiten → Baum“ war in Hell und
Dunkel kaum zu lesen.

- **Farben:** Alle drei Komponenten schrieben `hsl(var(--token))`. Seit die Tokens volle
  oklch-Farben sind, ist das ungültig – Kästen ohne Fläche und Rand, Linien ohne Farbe,
  schwarze Minikarte. Jetzt `var(--token)` und `color-mix(…)`; die Leinwand bekommt dazu
  `colorMode` aus dem Theme. Derselbe Fehler in `ScriptProgressMeter.svelte` ist mit behoben.
- **Kästen:** Karten im Stil der App (260 px, Titel 14 px, Text 12 px), Einstieg mit
  Badge, Hinweise als Badges. Griffe erscheinen erst beim Überfahren.
- **Linien:** Pfeilspitzen; nach „Anordnen“ folgen Linie und Antwort der Führung des
  Layouts, jede Antwort hat ihren eigenen freien Platz. Nach dem Verschieben von Hand
  gilt für die Linien dieses Kastens die einfache Führung; Antworten zwischen denselben
  zwei Kästen stehen dann untereinander.
- **Anordnen:** `treeLayout.ts` rechnet mit dagre (`@dagrejs/dagre`) statt mit festen
  Zellen – Kreuzungen minimiert, Platz für Antworten, Rückkanten umgedreht im Layout, der
  Einstieg bleibt oben. `layoutTree` behält seine Form (Import und Fassungen nutzen es).
- **Startansicht:** der Einstieg oben in lesbarer Größe statt „alles einpassen“; das Ganze
  zeigt der Knopf „Ansicht anpassen“ und ab sechs Abschnitten die Minikarte.
- **Griffe:** Ein nie gezogener Griff steht in der Datenbank als `""`, der Editor ersetzte
  nur `null` – solche Antworten hingen am rechten Griff. Jetzt `||`.

Geprüft mit `treeLayout.test.ts` (keine überlappenden Kästen und Antworten, Einstieg oben,
Schleifen) und im Browser mit einem Skript aus 27 Abschnitten und 41 Antworten: nach
„Anordnen“ keine Überlappung, Umbenennen, Verbinden, Löschen und Verschieben bleiben nach
dem Neuladen. Bestehende Skripte: einmal „Anordnen“ drücken.

## Gespräch per Spracherkennung

**Heute** drückst du nach deinem Abschnitt selbst „Gesagt – weiter"; ob du ihn richtig
gesagt hast, prüft niemand. Die Sprechübung kann das schon (`readAlong.ts`, Mitlaufen am
Text), entscheidet an einer Gabel aber selbst, statt sich die Antwort vorgeben zu lassen.

**Umsetzung.** In der Gesprächsübung die Spracherkennung der Sprechübung mitlaufen lassen:
am Ende des Abschnitts schaltet sie weiter, und die Abweichungen landen wie dort als
Übungsversuch.

**Fertig, wenn** ein Gespräch ohne Klick durchläuft: Kunde spricht, du sprichst, weiter.

## Was der Kunde sagt, getrennt von der Beschriftung

**Heute** liest die Stimme die Beschriftung des Zweigs vor. Aus Word kommen Beschriftungen
wie „Falls JA" oder „Entscheider gibt E-Mail-Adresse" — vorgelesen klingt das nicht nach
einem Kunden.

**Umsetzung.** Ein Feld „Was der Kunde sagt" am Zweig (`ScriptBranch`), im Baum-Editor
bearbeitbar; ist es leer, gilt die Beschriftung. Der Word-Import könnte es aus einem
Zitat in der Antwortzeile lesen.

**Fertig, wenn** ein aus Word eingelesenes Skript ohne Umschreiben der Beschriftungen
natürlich klingt.
