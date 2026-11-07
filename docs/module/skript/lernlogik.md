# Lernlogik: ein Übungsdurchgang

![Ein Übungsdurchgang](diagrams/4-uebungsdurchgang.drawio.svg)

Die Lernmethode steht nicht in den Seiten, sondern in reinen Funktionen unter
[`modules/scripts/frontend/lib/`](../../../modules/scripts/frontend/lib/) — und zwar, weil man Staffeln und
Score-Übergänge nicht anschauen, sondern nur durchrechnen kann.

- **[`review.ts`](../../../modules/scripts/frontend/lib/review.ts)** — die Staffel in Minuten:
  `0 · 20 · 180 · 1440 · 4320 · 10080 · 30240`. Sie beginnt **innerhalb** des Tages,
  weil die ersten Stunden nach dem Lernen die sind, in denen am meisten verloren geht.
  Die Stufe steigt erst nach **zwei** sauberen Durchgängen hintereinander: einer kann
  Glück sein. Ein Fehler fällt auf Stufe 1 zurück, nicht nach ganz unten.
- **[`cueLevels.ts`](../../../modules/scripts/frontend/lib/cueLevels.ts)** — fünf Stufen: Volltext →
  Anfangsbuchstaben → Satzanfänge → nur das Ziel → blind. Stufe 2 steht mit Absicht
  über 3. Die Stufe wird gespeichert und nicht aus dem Score gerechnet, weil sie nur
  nach dem Kriterium steigen und nach einem Fehler fallen darf — beides kann ein
  Score allein nicht ausdrücken.
- **[`gist.ts`](../../../modules/scripts/frontend/lib/gist.ts)** — wörtlich oder sinngemäss, pro Abschnitt
  (`grading`). Einstieg und Abschluss lohnen wörtlich, Bedarfsfragen klingen wörtlich
  gelernt aufgesagt.
- **[`chain.ts`](../../../modules/scripts/frontend/lib/chain.ts)** — A, dann A+B, dann A+B+C. Ein Abschnitt
  darf ab `SECURE_SCORE = 11` in die Kette; `scripts.chain_progress` merkt sich, wie
  weit sie reicht. Die Übergänge sind das, woran ein Skript sonst zerbricht.
- **[`scriptTree.ts`](../../../modules/scripts/frontend/lib/scriptTree.ts)** — ein Skript ist ein Baum aus
  Passagen, verbunden durch die Antworten der Gegenseite. Ein lineares Skript ist der
  entartete Fall, deshalb braucht es nirgends eine Sonderbehandlung.

Geschrieben wird an **einer** Stelle:
[`progressStore.ts`](../../../modules/scripts/frontend/lib/progressStore.ts). Drei Seiten erzeugen
Durchgänge (tippen, sprechen, Kette), und jede müsste Score, Hinweisstufe, Termin und
Protokoll gleich anfassen — dass sie es nicht taten, ist der Grund, warum die
gesprochene Übung einmal gar nichts gewertet hat. Ein Besuch schreibt höchstens zwei
Zeilen: einen Fehlschlag beim ersten Fehler und einen Treffer am Ende. Den Termin
setzt nur der Treffer, damit ein abgebrochener Durchgang nichts in die Zukunft
schiebt.

Der Mitschnitt läuft daneben: [`mediaRecorder`](../../../modules/scripts/frontend/lib/mediaRecorder.svelte.ts)
nimmt auf, [`recordingStorage`](../../../modules/scripts/frontend/lib/recordingStorage.ts) lädt hoch,
[`speechAnalysis`](../../../modules/scripts/frontend/lib/speechAnalysis.ts) dekodiert im Hauptfaden und
misst im Worker (16 kHz mono), [`deliveryRules`](../../../modules/scripts/frontend/lib/deliveryRules.ts)
macht daraus die fünf Vortragsregeln — langsam reden, Luft holen, laut, sauber
erkannt, kräftige Tonalität — plus die Füllwörter dazwischen. Die Schwellen sind
Orientierungswerte und stehen an einer Stelle, damit sie sich mit Erfahrung an einer
Stelle ändern lassen.

Erkannt wird wahlweise über die Web Speech API oder lokal über Whisper
([`whisperRecognition.svelte.ts`](../../../modules/scripts/frontend/lib/whisperRecognition.svelte.ts),
`@huggingface/transformers`, drei Modellgrössen). Lokal heisst: das Audio verlässt
den Rechner nicht, kostet aber Download und Rechenzeit.

## Durchgänge: das Ziel von 100

Neben der Staffel je Abschnitt gibt es einen Zähler je Skript: wie oft es **vom Anfang bis
zum Ende** durchgegangen wurde. Das Ziel ist 100. Er steht im Kopf der Skriptseite, also auf
allen ihren Unterseiten („37 / 100 Durchgänge" mit Balken), und nach jedem Durchgang kommt
eine kurze Meldung („Durchgang 38 von 100"). Über das Ziel hinaus wird weitergezählt, der
Balken bleibt dann voll.

Was als Durchgang zählt — mit oder ohne Fehler, denn die Bewertung läuft getrennt:

| Übung | Ein Durchgang ist … |
|---|---|
| Tippen | der letzte Abschnitt ist richtig, oder der Weg endet an einer Übergabe in ein anderes Skript — jeder Besuch beginnt an der Wurzel |
| Sprechen | ein Lauf, der beim ersten Wort begann und beim letzten ankam, ohne dass dort noch eine Verzweigung offen ist ([`isFullSpokenRun`](../../../modules/scripts/frontend/lib/scriptRuns.ts)) — Anhalten mittendrin oder Beginnen per Klick in der Mitte zählt nicht |
| Kette | die vollständige Kette, also das ganze Skript am Stück |
| Gespräch | eine Variante bis zu ihrem Ende — der gegangene Weg steht mit in der Zeile, siehe [Gespräch üben](gespraech.md) |

Jeder Durchgang ist eine Zeile in `script_runs` (Übung, Fassung, Zeitpunkt, beim Gespräch die Variante); der Zähler ist
deren Anzahl. Eine Zahl am Skript hätten zwei gleichzeitig endende Übungen einander
überschreiben können, und so bekommt die geplante Historie die Durchgänge gleich mit.
Gerechnet wird in [`scriptRuns.ts`](../../../modules/scripts/frontend/lib/scriptRuns.ts),
geschrieben und gehalten in
[`scriptRunCount.ts`](../../../modules/scripts/frontend/lib/scriptRunCount.ts) — ein Store, damit
die Zahl im Kopf sofort mitspringt.

