# Blockeditor

**Stand:** Plan vom 18. Oktober 2026. Gehört zu [Core 1.3.2](index.md), gebraucht zuerst von
[Learn 0.1](../../module/learn/roadmap/v0-1/index.md).

Ein Editor aus Blöcken, wie Notion: Mit `/` fügt man einen Block ein, man zieht Blöcke an
ihren Platz, gespeichert wird JSON. Er gehört dem **Core**, damit jedes Modul ihn nutzen kann.
Learn ist nur der erste Nutzer.

Quelle: die „Verbindliche Aktualisierung ModulStack Core + Learn" vom 18.10.2026 (PDF in
`unterlagen/Neue Module/`). Sie geht dem ursprünglichen Konzept vor.

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wem gehört der Editor? | dem Core (`core/frontend/editor/`). Der Core importiert Learn nie und setzt keine Daten von Learn voraus. Learn meldet eigene Blöcke über die Registry an |
| Tiptap? | **Nein**, vorerst nicht. Ein eigener Editor aus Blöcken. Text wird mit den Mitteln des Browsers bearbeitet, aufwendiger Rich Text ist nicht Teil des MVP |
| Format | **JSON mit Version** ist das Original. Markdown gibt es als Import und Export für Blöcke, die es abbilden können |
| Oberfläche | Svelte 5 mit Runes, die Bausteine in `core/frontend/design/ui/` (shadcn-svelte, Bits UI), die [Designrichtlinie](../../frontend/designrichtlinie.md). Keine zweite UI-Schicht |

## Was er kann

- **Registry der Blöcke:** Jeder Block meldet Art, Name (übersetzt), Symbol, Kategorie
  (Basis, Medien), Suchwörter, Vorgabe, Editor-Komponente, Lese-Komponente und bei Bedarf eine
  Übersetzung nach Markdown an. Module melden eigene Blöcke an, wie Widgets, mit dem Präfix
  ihrer Kennung (`learn.quiz`).
- **`/`-Menü:** ein Suchmenü, ganz mit der Tastatur bedienbar. Mit `/todo` bleibt nur die
  Checkliste übrig.
- **Blockpalette:** eine Liste der Blöcke mit Suche, nach Kategorie, zum Hineinziehen. Sie
  erzeugt **dieselben** Blöcke wie das Menü.
- **Ziehen und Tastatur:** jeder Block hat einen Griff, Verschieben geht auch mit der
  Tastatur. Am Handy gibt es Knöpfe statt Ziehen.
- **Rückgängig und Wiederholen**, Fokus und Cursor bleiben stehen, Kopieren und Einfügen.
- **Nur-Lese-Ansicht:** zeigt dasselbe gespeicherte JSON, ohne den Editor zu laden.
- **Markdown** importieren und exportieren. Ein Block ohne Markdown-Form (Video, Quiz)
  **verschwindet beim Export nicht still**, sondern bleibt als Kommentar mit seinem JSON
  erhalten oder wird ausdrücklich gemeldet.

**Blöcke im ersten Wurf:**

- Text: Absatz, Überschrift H1–H3, Aufzählung, nummerierte Liste, Checkliste, Zitat/Hinweis,
  Trennlinie;
- Verweise: Link/Knopf;
- Medien: Bild, Datei, Video, Audio, Einbettung.

Medienblöcke speichern nur eine Kennung aus der [Ablage des Core](index.md#medien-im-core).

## Format

```json
{ "schemaVersion": 1, "type": "doc", "content": [
  { "id": "b1", "type": "heading", "attrs": { "level": 2 }, "text": "Willkommen" },
  { "id": "b2", "type": "todo", "attrs": { "checked": false }, "text": "Erste Aufgabe" },
  { "id": "b3", "type": "video", "attrs": { "mediaId": "…", "posterId": null } }
] }
```

Jeder Block hat eine eigene `id`, damit Ziehen, Rückgängig und später Kommentare einen Block
wiederfinden. Kommt mit `schemaVersion` eine neue Fassung, hebt der Editor ältere Dokumente
beim Laden an. Gespeichert wird immer die aktuelle Fassung.

## Sicherheit

- Text wird als Text gezeichnet, nie als HTML. Was als HTML oder Markdown hereinkommt, wird
  beim Import bereinigt.
- Links nur mit `http`, `https` oder `mailto`. Einbettungen nur von zugelassenen Anbietern.
- Unbekannte Blöcke (etwa ein Block eines abgeschalteten Moduls) bleiben im JSON erhalten und
  erscheinen als Platzhalter, statt zu verschwinden.

## Abnahme

Aus der Aktualisierung vom 18.10.2026:

- Ein anderes Modul bindet den Editor ein, lädt ein Dokument, ändert und speichert es,
  **ohne dass Learn installiert ist**.
- `/todo`, `/video` und `/image` funktionieren.
- Blöcke lassen sich mit der Maus verschieben und mit der Tastatur bedienen.
- Die Nur-Lese-Ansicht zeigt denselben Inhalt ohne den Editor.

**Tests:** Der Core kommt ohne Learn aus (die Schichtprüfung tut das schon). Dazu JSON hin
und zurück, Markdown hin und zurück für die passenden Blöcke, das `/`-Menü, Ziehen und
Tastatur, Rückgängig.

## Schritte

| # | Schritt | Aufwand |
|---|---|---|
| 1 | Spike: Absatz, Überschrift, Checkliste, Video als Platzhalter, `/`-Menü, Ziehen, JSON speichern. Danach die Entscheidung hier festhalten | 2–3 Tage |
| 2 | Registry, alle Blöcke des ersten Wurfs, Palette, Nur-Lese-Ansicht | 3–4 Tage |
| 3 | Rückgängig, Tastatur, Kopieren und Einfügen, Handy | 2–3 Tage |
| 4 | Markdown hin und zurück, Bereinigung, Tests | 2 Tage |
| | **Zusammen** | **≈ 1½–2 Wochen** |
