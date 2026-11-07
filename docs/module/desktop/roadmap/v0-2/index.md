# Desktop 0.2 — Andocken wie unter Windows

**Status:** ✅ fertig (18. Oktober 2026). Braucht [Core 1.0.2](../../../../roadmap/v1-0-2/index.md)
(Fensterarten, `windowManager`); am Core ändert sich nichts.

## Neu in dieser Version

- **Neu:** **Fenster andocken:** Fenster andocken wie unter Windows: an den Rand ziehen teilt halb oder viertel, nach oben maximiert.
- **Neu:** **Layouts beim Ziehen:** Beim Ziehen erscheint oben eine kleine Leiste mit Layouts.
- **Geändert:** **Milchglas in der Titelleiste:** Die Titelleiste der Fenster hat das Milchglas der Kopfzeile.

Gewünscht am 18. Oktober 2026: Fenster sollen sich anordnen lassen wie unter Windows 11 —
an den Rand ziehen, und eine kleine Leiste mit Layouts beim Ziehen.

| Punkt | Status |
|---|---|
| [An den Rand ziehen](#an-den-rand-ziehen) | ✅ |
| [Leiste mit Layouts](#leiste-mit-layouts) | ✅ |
| [Layouts am Maximieren-Knopf](#layouts-am-maximieren-knopf) | ✅ |
| [Wegziehen stellt wieder her](#wegziehen-stellt-wieder-her) | ✅ |
| [Zustand des Andockens](#zustand-des-andockens) | ✅ |
| [Texte der Fenster auf Deutsch und Englisch](#texte-der-fenster-auf-deutsch-und-englisch) | ✅ |

## An den Rand ziehen

Erreicht der Zeiger beim Ziehen den Rand der Fensterfläche (unter der Kopfzeile), zeigt
eine durchscheinende Fläche das Ziel; beim Loslassen nimmt das Fenster sie ein:

- links oder rechts: die Hälfte, volle Höhe
- in den Ecken links und rechts: ein Viertel
- oben: maximieren

Ein Layout, dessen Bereiche unter die Mindestgrösse der Fenster (360 × 240 px) fielen,
gibt es auf der Fläche nicht; unter 720 px Breite dockt seitlich also nichts an. Unter
640 px sind Fenster ohnehin Vollbild, dort zieht man nicht.

✅ **Erledigt:** `lib/snap.ts` (`edgeTarget`, `zoneRect`, `fits`), Vorschau in
`WindowLayer.svelte` hinter dem gezogenen Fenster. Die Vorschau gleitet von Ziel zu Ziel,
ohne Bewegung bei „Bewegung reduzieren“.

## Leiste mit Layouts

Solange ein Fenster gezogen wird, steht oben in der Mitte der Fläche eine kleine Leiste mit
Milchglas: Hälften, zwei Drittel links, zwei Drittel rechts, Drittel, Viertel. Der Bereich
unter dem Zeiger leuchtet in der Akzentfarbe, die Vorschau zeigt ihn auf der Fläche; beim
Loslassen nimmt das Fenster ihn ein. Mit dem Ziehen verschwindet die Leiste.

✅ **Erledigt:** Getroffen wird nach der Lage (`barGeometry`, `barHit`), nicht über
Ereignisse der Leiste — der Zeiger ist beim Ziehen vom Fenster eingefangen. Darum geht es
mit Maus, Finger und Stift gleich. Über der Leiste bleibt ein Rand frei zum Maximieren.

## Layouts am Maximieren-Knopf

Bleibt die Maus kurz auf dem Maximieren-Knopf, öffnet sich ein Menü mit denselben Layouts;
ein Klick auf einen Bereich dockt das Fenster dort an. Am Finger gibt es das nicht (kein
Überfahren), dort zieht man.

✅ **Erledigt:** `Popover` des Core, am Knopf verankert (`customAnchor`), Vorschaubilder aus
`SnapThumb.svelte`.

## Wegziehen stellt wieder her

Ein angedocktes oder maximiertes Fenster, an der Titelleiste weggezogen, bekommt seine
Grösse von vorher zurück. Der Zeiger bleibt im selben Verhältnis auf der Titelleiste
(`restoreUnderPointer`). Erst ab 4 px Bewegung — ein Doppelklick löst nichts. Wer die
Grösse eines angedockten Fensters an den Griffen ändert, löst es ebenfalls.

✅ **Erledigt.**

## Zustand des Andockens

Ob ein Fenster angedockt ist, an welchem Bereich, und seine Lage vorher, steht in
`lib/snapState.svelte.ts` neben dem Zustand der Fenster im Core (`windowManager`). Der Core
kennt nur „normal“, „minimiert“, „maximiert“ und bleibt unverändert. Ändert sich die Grösse
des Browsers, folgen angedockte Fenster ihrem Bereich; ein geschlossenes vergisst ihn.

✅ **Erledigt.** **Offen:** Über ein Neuladen bleibt das Andocken nicht erhalten — der Core
speichert die Fenster selbst nicht (nach dem Neuladen sind sie zu). Sollen Fenster ein
Neuladen überleben, ist das ein Punkt für die Core-Roadmap; das Andocken ginge dann mit.

## Texte der Fenster auf Deutsch und Englisch

Erster Teil von [Englisch](../index.md#englisch): Das Modul bringt `messages` in
`register()` mit (`frontend/messages.ts`). Darüber laufen die Knöpfe der Titelleiste, die
Meldungen der Fensterebene und die Namen der Bereiche.

✅ **Erledigt.** Taskleiste und „Support“ sind noch deutsch.

**Fertig, wenn:**

- ein Fenster an den Rand und auf die Leiste gezogen andockt und weggezogen seine Grösse
  zurückbekommt
- `npm run check`, `npx vitest run modules/desktop` und `mkdocs build --strict` grün sind

✅ **Erledigt:** `snap.test.ts` (23 Tests) prüft Bereiche, Ränder, Leiste und Wiederherstellen.
