# Blockeditor

**Status:** ✅ Schritte 1–4 fertig (11.11.2026), Schritte 5–6 später; Plan Fassung 2 (8.11.2026) – nach der Prüfung mit dem Elephant-Goldfish Model überarbeitet ·
**Gehört zu:** [Core 1.3.11](../v1-3-11/index.md) (der Plan liegt weiter bei 1.3.2) · **Gebraucht von:**
[Learn 0.1](../../module/learn/roadmap/v0-1/index.md) (Lektionen) und [Learn 0.2](../../module/learn/roadmap/v0-2/index.md)
(Artikel der [Wissensdatenbank](../../module/learn/wissen.md))

Ein Editor aus Blöcken: mit `/` fügt man einen Block ein, Blöcke lassen sich verschieben, gespeichert wird JSON. Er
gehört dem **Core**, damit jedes Modul ihn nutzen kann; Learn ist nur der erste Nutzer.

## Ziel und Nicht-Ziele

**Ziel:** ein Dokument aus Blöcken, das jedes Modul einbinden kann – mit Prüfung am Server für jeden Weg (API, Import,
MCP, Volltext), Text mit Fett, Kursiv, Code und Links, ohne dass je HTML gespeichert oder gezeichnet wird.

**Nicht-Ziele im ersten Wurf:** keine Auswahl über mehrere Blöcke hinweg, kein gleichzeitiges Bearbeiten (Konflikte
meldet die Revision des Moduls), kein Zusammenführen je Block, keine verschachtelten Blöcke, keine Kommentare und keine
Einbettungen (Schritt 5). Die Blockpalette zum Hineinziehen ist aus Schritt 5 vorgezogen (Schritt 3a).

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wem gehört der Editor? | dem Core: `core/frontend/editor/` und `core/backend/platform/blockdoc.py`. Der Core kennt kein Modul; Module melden eigene Blöcke an |
| Wie wird Text bearbeitet? | **ein wachsendes `<textarea>` je Block**, Fett, Kursiv, Code und Links als kurze Schreibweise (`**fett**`, `*kursiv*`, `` `code` ``, `[Text](https://…)`), die beim Verlassen des Feldes zu Abschnitten wird. IME, Rechtschreibung, Handy und Screenreader liefert der Browser – kein eigenes `contenteditable` |
| Rich Text wie in Notion? | später, hinter einer Schnittstelle `TextEngine` (Feld je Block). Kandidat ist Tiptap/ProseMirror nur als Text-Engine, nicht als Dokumentmodell – Vergleich in Schritt 6 |
| Format | **JSON mit Version** ist das Original; Text ab Version 1 als **Abschnitte mit Marken**. Markdown ist Import und Export |
| Prüfung | am Server, für jeden Weg gleich: `blockdoc.validate` mit Grenzen, Links nach den Regeln von `safeHref`, `DataRuleError` |
| Oberfläche | Svelte 5, `core/frontend/design/ui/` (`ui/command` für das `/`-Menü), [Designrichtlinie](../../frontend/designrichtlinie.md); keine zweite UI-Schicht |

## Format

```json
{ "schemaVersion": 1, "content": [
  { "id": "5f0c…", "type": "heading", "attrs": { "level": 2 }, "text": [{ "text": "Willkommen" }] },
  { "id": "9a1e…", "type": "paragraph", "text": [
      { "text": "Siehe " },
      { "text": "Handbuch", "marks": ["link"], "href": "https://example.org/handbuch" },
      { "text": " und " }, { "text": "nichts löschen", "marks": ["bold"] } ] },
  { "id": "c3d2…", "type": "todo", "attrs": { "checked": false }, "text": [{ "text": "Erste Aufgabe" }] },
  { "id": "e7b4…", "type": "image", "attrs": { "media": "d41f…", "alt": "Schaltplan" } }
] }
```

| Block | `type` | `attrs` | `text` |
|---|---|---|---|
| Absatz | `paragraph` | – | ja |
| Überschrift | `heading` | `level`: 1–3 | ja |
| Aufzählung, nummeriert | `bullet`, `numbered` | – (jeder Punkt ein Block) | ja |
| Checkliste | `todo` | `checked` | ja |
| Zitat, Hinweis | `quote` | `variant`: `quote`/`info`/`warning` | ja |
| Trennlinie | `divider` | – | nein |
| Knopf | `button` | `href` | ja (Beschriftung) |
| Bild | `image` | `media`, `alt` (Pflicht beim Veröffentlichen) | nein |
| Datei, Video, Audio | `file`, `video`, `audio` | `media`, bei Video `poster`, `captions` (Kennung einer Untertiteldatei) | nein |
| eines Moduls | `<modul>.<name>` (`learn.quiz`) | vom Modul geprüft (`register_block`) | wie angemeldet |

- **Abschnitt:** `{ "text": "…", "marks"?: ["bold"|"italic"|"code"|"link"], "href"? }` – `href` nur bei `link`.
- **`id`:** `crypto.randomUUID()`; eindeutig im Dokument; beim Duplizieren und Einfügen neu; doppelte repariert
  `upgrade` (zweite bekommt eine neue).
- **Version:** `blockdoc.upgrade` hebt alte Fassungen an – am Server, damit Volltext, MCP und Export immer die aktuelle
  sehen; dieselbe Funktion gibt es in `schema.ts`. Ein Dokument mit **neuerer** `schemaVersion` öffnet nur zum Lesen,
  Speichern lehnt der Server ab.
- **Unbekannte Blöcke** (Modul aus, Erweiterung aus) bleiben unverändert erhalten. Der Server prüft dann nur die
  Grenzen, die Ansicht zeigt einen Platzhalter, den man verschieben und löschen, aber nicht bearbeiten kann.

## Prüfung am Server – `blockdoc.py`

| Funktion | Was |
|---|---|
| `validate(doc) -> doc` | Schema, `schemaVersion`, Grenzen, Marken aus der festen Liste, `href` wie `safeHref` (`http`, `https`, `mailto`, `tel`, Pfade der App), `attrs` der Core-Blöcke, `attrs` von Modulblöcken über `register_block`; Fehler als `DataRuleError` ohne Inhalt |
| `upgrade(doc) -> doc` | alte Fassungen anheben, doppelte `id` reparieren |
| `plain_text(doc) -> str` | Text ohne Marken, für Volltext, KI und `wissen_lesen` |
| `media_ids(doc) -> set[str]` | alle Kennungen von Medien – **das Modul prüft beim Speichern jede**: gehört sie zum Datensatz oder darf der Schreibende sie lesen; sonst `DataRuleError`. Sonst könnte man eine fremde Datei in eine Lektion einhängen |
| `register_block(type, *, module, check)` | ein Modul meldet in `ready()` die Prüfung der `attrs` seines Blocks an; Kennung mit Präfix des Moduls, doppelt → Fehler beim Start; „aus heißt aus“ |

**Grenzen** (eine Quelle, `blockdoc.LIMITS`, im Frontend gespiegelt): 512 KB JSON, 2 000 Blöcke, 20 000 Zeichen je
Block, 500 Abschnitte je Block, `id` und `type` je 64 Zeichen, `href` 2 000 Zeichen, `alt` 500 Zeichen.

Jeder Endpunkt, der ein Dokument speichert (API, Import, MCP, Automationen), ruft `validate` – ein Test je Modul zeigt
das. Die Revision (`409` bei Konflikt) gehört dem Modul; der Editor behält bei einem Konflikt die lokale Fassung.

## Frontend

**Einbinden:**

```svelte
<BlockEditor bind:doc {media} blocks={['paragraph', 'heading', 'todo', 'image', 'learn.quiz']} />
<BlockView {doc} {media} />
```

- `media`: `{ upload(file) → Promise<{ id }>, url(id) → string }` vom einbindenden Modul. Der Editor kennt die
  Ablage nicht; Learn nutzt die [Medien im Core](../v1-3-11/index.md), sobald sie da sind, bis dahin seine eigene.
- `blocks`: welche Blöcke das `/`-Menü anbietet (ohne Angabe alle). Gespeichert wird vom Modul – der Editor meldet
  nur Änderungen (`bind:doc`).
- `BlockView` zeichnet aus dem JSON, ohne den Editor zu laden (eigene Datei, der Editor per `import()`).

**Registry:** wie bei den Widgets – `ModuleEntry.blocks?: BlockDefinition[]` (`registry.ts`), Getter `modules.blocks`
(nur eingeschaltete Module, `registry.svelte.ts`), `collectBlocks()` mit `BlockRegistryError` (doppelte Kennung, Präfix
fehlt). Blöcke des Core ohne Präfix. `BlockDefinition`: `type`, `title` und `keywords` als `t()`-Schlüssel, `icon`,
`category`, `create()`, `edit`/`view` als Loader, `toMarkdown?`/`fromMarkdown?`, `plainText?`.

**Bedienung:**

- **Tasten im Feld:** Enter teilt den Block, Backspace am Anfang verbindet mit dem vorigen, Pfeil hoch/runter am Rand
  springt in den Nachbarn, `/` am Anfang eines leeren Blocks öffnet das Menü.
- **`/`-Menü:** `ui/command` im Popover, sucht in beiden Sprachen und im `type`; `/todo` lässt nur die Checkliste
  übrig. Rollen `combobox`/`listbox`.
- **Verschieben:** Griff mit der Maus; Alt + Pfeil mit der Tastatur; am Handy Knöpfe hoch/runter. Die Logik kommt aus
  `core/frontend/shell/sideList.ts` (`dropIndex`, `keyIndex`, `reorder`), herausgehoben nach
  `core/frontend/design/reorder.ts`. Ansage über `aria-live` („Block 3 von 7“).
- **Palette:** `BlockPalette.svelte` neben dem Editor – Suche, Gruppen (Text, Medien, Weitere), Kacheln. Eine Kachel
  zieht man an eine Stelle im Text (Linie zeigt, wo) oder klickt sie (fügt an der Cursorstelle ein; am Handy der einzige
  Weg). Dateien aus dem Finder/Explorer auf den Editor ziehen ergibt je Datei den passenden Medienblock. Angeboten wird
  dasselbe wie im `/`-Menü (`offeredBlocks`).
- **Rückgängig:** eigener Stapel aus Schnappschüssen des Dokuments, Tippen in einem Block innerhalb einer Sekunde ein
  Schritt, höchstens 100 Schritte, Cursor über `id` und Versatz zurück. ⌘Z/Strg+Z fängt der Editor ab, damit es
  nur einen Verlauf gibt.
- **Einfügen:** `text/plain` immer; HTML nur über `DOMParser` mit fester Liste (Absatz, Überschrift, Liste, fett,
  kursiv, Code, Link) ins Modell – nie ins DOM, Links durch `safeHref`.
- **Texte** (Namen der Blöcke, Platzhalter) über `t()`, bei Modulen über ihre `messages`.

## Markdown

- Parser: `parseInline`/`parseMarkdown` aus `modules/projekte/extensions/bausteine/frontend/logic.ts` ziehen in den
  Core (`core/frontend/editor/markdown.ts`), die Erweiterung nutzt danach die Fassung des Core. Kein neues Paket.
- Export: Blöcke ohne Markdown-Form als Kommentar `<!-- websuite:block <base64url(JSON)> -->` (so kann `-->` nicht
  vorkommen); Import prüft ihn wie jede fremde Eingabe (`validate`). Kennungen von Medien gehen mit – sie sind keine
  Berechtigung, beim Speichern prüft das Modul sie neu.

## Alternativen

| Weg | Warum nicht (jetzt) |
|---|---|
| Eigenes `contenteditable` (Fassung 1) | IME, Android-Tastaturen, Einfügen aus Word, Konflikt mit dem Rückgängig des Browsers – hoher Aufwand, viele Fehler |
| Tiptap/ProseMirror als Dokumentmodell | eigenes Schema neben unserem, schwerer am Server zu prüfen; als **Text-Engine je Block** später möglich (Schritt 6) |
| Editor.js | speichert Inline-Formate als HTML im JSON – widerspricht „nie HTML“ |
| Lexical | Svelte-Bindung nur aus der Community |
| BlockNote | nur React, Teile GPL |

## Risiken

| Risiko | Gegenmittel |
|---|---|
| Kurzschreibweise statt sichtbarem Fett fühlt sich weniger wie Notion an | Vorschau beim Verlassen des Feldes; Schritt 6 prüft Tiptap als Text-Engine mit Kriterien |
| Modul vergisst `validate` oder `media_ids` | Test im Sicherheitsvertrag: Endpunkte, die Blockdokumente speichern, rufen `validate`; Test je Modul |
| Große Dokumente machen den Editor träge | Grenzen; jeder Block eigenes Feld, Rückgängig mit Obergrenze |
| Einbettungen verraten Besuche an Dritte | erst in Schritt 5, nur Anbieter + Kennung aus fester Liste, Klick zum Laden, `iframe sandbox`, `frame-src` |

## Dateien

| Datei | Was |
|---|---|
| `core/backend/platform/blockdoc.py`, `test_blockdoc.py` (neu) | `validate`, `upgrade`, `plain_text`, `media_ids`, `register_block`, `LIMITS` |
| `core/frontend/editor/` (neu) | `schema.ts` (Typen, `upgrade`, Grenzen), `inline.ts` (Kurzschreibweise ↔ Abschnitte), `history.ts`, `blocks.ts` (Registry), `markdown.ts`, `BlockEditor.svelte`, `BlockView.svelte`, `BlockPalette.svelte`, `MediaBlock.svelte`, Blöcke unter `blocks/`, Tests `*.test.ts`, `editor.browser.mjs` |
| `core/frontend/design/reorder.ts` (neu) | aus `sideList.ts` herausgehoben |
| `core/frontend/shell/registry.ts`, `registry.svelte.ts` | `blocks`, `modules.blocks` |
| `core/frontend/i18n/messages/` | Namen der Blöcke, Bedienung |
| `src/routes/dev/editor/` | Prüfseite nur in der Entwicklung, für den Browsertest ohne Learn |
| `docs/frontend/blockeditor.md` | Einbinden für Entwickler |

**Erledigt:** Schritt 1 (8.11.2026) – `core/backend/platform/blockdoc.py` (`validate`, `upgrade`, `plain_text`,
`media_ids`, `safe_href`, `LIMITS`), `register_block` in der Registry, im Browser `core/frontend/editor/schema.ts` und
`inline.ts` (kurze Schreibweise ↔ Abschnitte); ein Test hält die Grenzen beider Seiten gleich.

**Erledigt:** Schritt 2 (11.11.2026) – `BlockEditor.svelte` mit einem `<textarea>` je Textblock, Vorschau der
Auszeichnung ohne Fokus (Klick setzt den Cursor an dieselbe Stelle), Enter/Backspace/Pfeile, `/`-Menü, Verschieben mit
Griff, Alt + Pfeil und Knöpfen am Handy (`design/reorder.ts`), eigener Verlauf mit Cursor (`history.ts`), `BlockView`,
Registry (`ModuleEntry.blocks`, `modules.blocks`), Prüfseite `/dev/editor` mit `editor.browser.mjs`; Doku
[Blockeditor](../../frontend/blockeditor.md).

**Erledigt:** Schritt 3 und 3a (11.11.2026) – Medienblöcke in `MediaBlock.svelte`: leer ein Kasten zum Wählen oder
Hineinziehen, dann Vorschau, beim Bild Alt-Text, beim Video Untertitel (`.vtt`), Datei mit Namen (`attrs.name`, am
Server geprüft); Fehler beim Hochladen als Toast. `BlockPalette.svelte` mit Suche, Gruppen und Kacheln, ziehen oder
klicken (`editor.insert`); Dateien auf den Editor ziehen. Eigene Symbole je Block (`ICON_NAMES` erweitert).

**Erledigt:** Schritt 4 (11.11.2026) – `markdown.ts` (`toMarkdown`, `fromMarkdown`): Überschriften, Listen,
Checklisten (`- [ ]`), Zitate und Hinweise (`> [!NOTE]`, `> [!WARNING]`), Trennlinie, harte Umbrüche; Blöcke ohne
Markdown-Form als `<!-- websuite:block … -->`, beim Lesen als fremde Eingabe behandelt; Text, der wie Markdown
aussähe, wird geschützt. `paste.ts`: HTML aus der Zwischenablage nach fester Liste zu Blöcken (auch fett/kursiv aus
Google Docs), mehrzeiliger Text als Markdown, Dateien als Medienblöcke. Die Bausteine der Projekte lesen „So erstellst
du das“ jetzt mit dem Core und zeichnen es mit `BlockView`; ihr eigener Parser ist weg. Nicht unterstützt:
`_kursiv_` und `__fett__` (bleiben Text), Code-Blöcke mit ```` ``` ````, Tabellen.

## Abnahme

- Die Prüfseite bindet den Editor ein, lädt, ändert und speichert ein Dokument – **ohne Learn**; Learn 0.1 dann als
  erstes Modul.
- `/todo`, `/image` und `/video` funktionieren; Fett und Links im Text bleiben beim Speichern, Laden und über Markdown
  erhalten.
- Verschieben mit Maus, Tastatur und am Handy; Rückgängig stellt Inhalt und Cursor her.
- `BlockView` zeigt denselben Inhalt; `validate` lehnt zu Großes, `javascript:`-Links und fremde Medien ab.

## Schritte

| # | Schritt | Prüfpunkt | Aufwand | Status |
|---|---|---|---|---|
| 1 | `blockdoc.py` und `schema.ts`: Format, `validate`, `upgrade`, `plain_text`, `media_ids`, Grenzen, `register_block` | pytest, vitest: böses JSON, Links, Grenzen, alte Fassung | 1½ Tage | ✅ |
| 2 | Rahmen: Textblöcke mit Kurzschreibweise, Tasten, `/`-Menü, Verschieben, Rückgängig, `BlockView`, Registry, Prüfseite | vitest (Logik), `editor.browser.mjs` | 4–5 Tage | ✅ |
| 3 | Medienblöcke über `media` (Bild, Datei, Video, Audio), Alt-Text | Browsertest mit Ablage der Prüfseite | 2 Tage | ✅ |
| 3a | Blockpalette: Kacheln ziehen oder klicken, Dateien hineinziehen (vorgezogen aus 5) | Browsertest | 1 Tag | ✅ |
| 4 | Markdown hin und zurück, Einfügen aus HTML, Parser in den Core | vitest hin und zurück | 2 Tage | ✅ |
| 5 | Einbettungen (feste Liste, Klick zum Laden); weitere Blöcke: Link-Karte, Dateigalerie | Browsertest, CSP | 2 Tage | ○ später |
| 6 | Vergleich Rich Text: Tiptap als `TextEngine` gegen die Kurzschreibweise – IME (deutsch, japanisch), Safari iOS, Chrome Android, VoiceOver, Einfügen aus Word, Größe; Ergebnis hier festhalten | Messung | 1–2 Tage | ○ später |
| | **Zusammen (1–4)** | | **≈ 2–2½ Wochen** | |
