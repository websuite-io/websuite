# Blockeditor

Ein Dokument aus Blöcken (Absatz, Überschrift, Liste, Checkliste, Hinweis, Knopf, Medien, Blöcke der Module), mit `/`
eingefügt, mit Griff, Alt + Pfeil oder am Handy mit Knöpfen verschoben. Gespeichert wird JSON, nie HTML. Der Baustein
liegt im Core (`core/frontend/editor/`, am Server `core/backend/platform/blockdoc.py`); Plan und Entscheidungen:
[Roadmap – Blockeditor](../roadmap/v1-3-2/blockeditor.md).

| Datei | Was |
|---|---|
| `schema.ts` | Typen, `upgrade`, `LIMITS` (gleich wie `blockdoc.LIMITS`, ein Test hält sie gleich) |
| `inline.ts` | kurze Schreibweise (`**fett**`, `*kursiv*`, `` `code` ``, `[Text](https://…)`) ↔ Abschnitte |
| `ops.ts` | teilen, verbinden, einfügen, verschieben – ohne Svelte, getestet in `editor.test.ts` |
| `history.ts` | Rückgängig und Wiederholen mit Cursor |
| `blocks.ts` | Blöcke des Core, `collectBlocks`, `matchBlocks` (das `/`-Menü) |
| `BlockEditor.svelte`, `BlockView.svelte` | Bearbeiten und Lesen |
| `BlockPalette.svelte` | Kacheln zum Ziehen oder Klicken |
| `MediaBlock.svelte` | Bild, Video, Audio, Datei im Editor |
| `markdown.ts` | `toMarkdown`, `fromMarkdown` – Import und Export |
| `paste.ts` | HTML aus der Zwischenablage → Blöcke (`htmlToBlocks`) |

## Einbinden

```svelte
<BlockEditor bind:this={editor} bind:doc {media} blocks={['paragraph', 'heading', 'todo', 'image', 'learn.quiz']} label={t('learn.lesson.content')} />
<BlockPalette {media} blocks={['paragraph', 'heading', 'todo', 'image', 'learn.quiz']} oninsert={(block) => editor.insert(block)} />
<BlockView {doc} {media} />
```

- `doc` – das Dokument (`{ schemaVersion: 1, content: [...] }`); der Editor meldet jede Änderung über `bind:doc`.
  **Speichern tut das Modul**, mit seiner Revision; der Editor behält bei einem Konflikt die lokale Fassung.
- `media` – `{ upload(file) → Promise<{ id }>, url(id) → string }`; für die Ablage des Core `coreMedia(ort)`
  ([Medien](../backend/medien.md)). Ohne `media` bietet das `/`-Menü keine Medienblöcke an.
- `blocks` – welche Arten das `/`-Menü anbietet; ohne Angabe alle.
- `readonly` – nur lesen. Ein Dokument mit neuerer `schemaVersion` öffnet immer nur zum Lesen.
- `BlockView` lädt den Editor nicht; zum Lesen nur sie einbinden.
- `BlockPalette` ist freiwillig (etwa in der Seitenleiste der Seite). Eine Kachel zieht man an eine Stelle im Editor
  oder klickt sie – `editor.insert(block)` fügt dann an der Cursorstelle ein. Ihr `blocks` und `media` wie beim Editor.

**Medien:** Mit `media` bietet der Editor Bild, Video, Audio und Datei an. Ein leerer Medienblock zeigt „… wählen“ und
nimmt eine hineingezogene Datei an; Dateien, die auf den Editor gezogen werden, werden je ein passender Medienblock.
`upload` ist Sache des Moduls (Größe, Arten, Rechte prüft sein Server); scheitert er, zeigt der Editor einen Toast. In
`attrs` steht nur die Kennung (`media`, beim Video `poster` und `captions`), bei Datei und Audio der Name (`name`),
beim Bild der Alt-Text (`alt`) – Pflicht vor dem Veröffentlichen, das prüft das Modul.

Ein Textblock ist ein wachsendes `<textarea>`. Ohne Fokus zeigt er die Auszeichnung als Vorschau, ein Klick setzt den
Cursor an dieselbe Stelle der kurzen Schreibweise.

## Markdown und Einfügen

`toMarkdown(doc)` und `fromMarkdown(text)` übersetzen hin und zurück – Überschriften (`#`–`###`), Listen, Checklisten
(`- [ ]`, `- [x]`), Zitate und Hinweise (`> [!NOTE]`, `> [!WARNING]`), Trennlinie, Text mit der kurzen Schreibweise.
Blöcke ohne Markdown-Form (Medien, Knopf, Blöcke der Module) stehen als `<!-- websuite:block <base64url(JSON)> -->` im
Text. Was aus Markdown kommt, ist fremde Eingabe: gespeichert wird es nur über `blockdoc.validate`, Medien-Kennungen
prüft das Modul neu. Für Markdown, das nur angezeigt wird: `<BlockView doc={fromMarkdown(text)} />` (so die Bausteine
der Projekte).

Beim **Einfügen** wird HTML aus der Zwischenablage nach einer festen Liste zu Blöcken (`htmlToBlocks`, nie DOM),
mehrzeiliger Text als Markdown gelesen und eine Datei (mit `media`) ein Medienblock. Ein einzelner Absatz kommt an den
Cursor, mehrere Blöcke teilen den Block. Arten, die der Editor nicht anbietet (`blocks`), werden Absätze.

## Speichern am Server

Jeder Weg, der ein Dokument speichert (API, Import, MCP, Automationen), ruft `blockdoc.validate(doc)` und prüft jede
Kennung aus `blockdoc.media_ids(doc)` gegen den eigenen Datensatz oder die Leserechte des Schreibenden – sonst
`DataRuleError`. Für Suche und KI liefert `blockdoc.plain_text(doc)` den Text ohne Marken.

## Eigene Blöcke eines Moduls

Im Browser in `register()`, wie Widgets:

```ts
blocks: [{
  type: 'learn.quiz', title: 'learn.block.quiz', icon: 'ListChecks', category: 'other',
  create: () => ({ questions: [] }),
  edit: () => import('./blocks/QuizEdit.svelte'),
  view: () => import('./blocks/QuizView.svelte')
}]
```

Die Komponenten bekommen `{ block, readonly, onchange? }`; `onchange({ attrs, text })` ändert den Block. Am Server in
`ready()`:

```python
register_block("learn.quiz", module="learn", check=check_quiz, media=("image",))  # Schlüssel in attrs mit Medien
```

`check(attrs) -> attrs` gibt die bereinigten `attrs` zurück oder wirft `DataRuleError`; `media` nennt die Schlüssel in
`attrs`, die Kennungen von Medien tragen – sie kommen in `media_ids`. Die Art beginnt mit dem Modulnamen; doppelt
→ Fehler beim Start. Ist das Modul aus, bleibt der Block im Dokument erhalten, der Editor zeigt einen Platzhalter, den
man verschieben und löschen kann.

## Prüfen

- `npx vitest run core/frontend/editor` – Format, kurze Schreibweise, Operationen, Verlauf, Registry.
- `npm run test:browser -- --nur core` – die Prüfseite `/dev/editor` (nur in der Entwicklung) im echten Browser.
- `.venv/bin/pytest core/backend/platform/test_blockdoc.py` – Prüfung am Server.
