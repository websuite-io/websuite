/**
 * Markdown ↔ Blockdokument - Import und Export des Blockeditors (`docs/roadmap/v1-3-2/blockeditor.md`).
 *
 * Das Original bleibt JSON; Markdown ist der Weg hinein und hinaus. Text mit Marken geht über die kurze
 * Schreibweise (`inline.ts`, Markdown-nah: `**fett**`, `*kursiv*`, `` `code` ``, `[Text](https://…)`).
 *
 * | Block | Markdown |
 * |---|---|
 * | Überschrift 1–3 | `#`, `##`, `###` (tiefere werden 3) |
 * | Aufzählung, nummeriert, Checkliste | `- `, `1. `, `- [ ] `/`- [x] ` |
 * | Zitat, Hinweis, Warnung | `> `, `> [!NOTE]`, `> [!WARNING]` (wie GitHub) |
 * | Trennlinie | `---` |
 * | Bild, Medien, Knopf, Blöcke der Module | `<!-- websuite:block <base64url(JSON)> -->` |
 *
 * Der Kommentar ist base64url, so kann `-->` nicht darin vorkommen. Beim Import ist er fremde Eingabe wie jede
 * andere: hier nur Form und Größe, am Server prüft `blockdoc.validate` beim Speichern alles. Kennungen von
 * Medien gehen mit, sind aber keine Berechtigung - das Modul prüft sie beim Speichern neu.
 *
 * Rohes HTML im Markdown bleibt Text; Links gehen durch `safeHref` (in `toSpans`).
 */

import { toShorthand, toSpans } from './inline.ts';
import { listNumber } from './ops.ts';
import { LIMITS, emptyDoc, newBlock, newId, type Block, type BlockDoc, type Span } from './schema.ts';

const COMMENT = /^<!--\s*websuite:block\s+([A-Za-z0-9_-]+)\s*-->$/;
const LIST_TYPES = new Set(['bullet', 'numbered', 'todo']);
const INFO = new Set(['NOTE', 'INFO', 'TIP']);
const WARNING = new Set(['WARNING', 'CAUTION', 'IMPORTANT']);

function encode(value: unknown): string {
  const bytes = new TextEncoder().encode(JSON.stringify(value));
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function decode(text: string): unknown {
  if (text.length > (LIMITS.bytes * 4) / 3 + 4) return null;
  try {
    const binary = atob(text.replace(/-/g, '+').replace(/_/g, '/'));
    return JSON.parse(new TextDecoder().decode(Uint8Array.from(binary, (c) => c.charCodeAt(0))));
  } catch {
    return null;
  }
}

/**
 * Text, der als Markdown etwas anderes hiesse (`# `, `- `, `1. `, `> `, `---`, `<!--`), bekommt am
 * Zeilenanfang einen `\`. Zeilenumbrüche im Block werden harte Umbrüche (`\` am Zeilenende).
 */
function textOut(spans: Span[] | undefined): string {
  return toShorthand(spans)
    .split('\n')
    .map((line) => line.replace(/^(\s*)([#>+<-]|\d+(?=[.)]))/, (_, space: string, mark: string) => (/\d/.test(mark) ? `${space}${mark}\\` : `${space}\\${mark}`)))
    .join('\\\n');
}

/** Gegenstück zu `textOut` für eine Zeile: den schützenden `\` am Anfang wieder weg. */
function unescapeStart(line: string): string {
  return line.replace(/^\\([#>+<-])/, '$1').replace(/^(\d+)\\([.)])/, '$1$2');
}

function blockOut(block: Block, doc: BlockDoc, index: number): string {
  const attrs = block.attrs ?? {};
  switch (block.type) {
    case 'paragraph':
      return textOut(block.text);
    case 'heading':
      return `${'#'.repeat(Math.min(3, Math.max(1, Number(attrs.level) || 2)))} ${textOut(block.text).replace(/\\\n/g, ' ')}`;
    case 'bullet':
      return `- ${textOut(block.text).replace(/\\\n/g, ' ')}`;
    case 'numbered':
      return `${listNumber(doc, index)}. ${textOut(block.text).replace(/\\\n/g, ' ')}`;
    case 'todo':
      return `- [${attrs.checked ? 'x' : ' '}] ${textOut(block.text).replace(/\\\n/g, ' ')}`;
    case 'quote': {
      const head = attrs.variant === 'info' ? ['[!NOTE]'] : attrs.variant === 'warning' ? ['[!WARNING]'] : [];
      return [...head, ...toShorthand(block.text).split('\n')].map((line) => `> ${line}`.trimEnd()).join('\n');
    }
    case 'divider':
      return '---';
    default: {
      const { id: _id, ...rest } = block;
      return `<!-- websuite:block ${encode(rest)} -->`;
    }
  }
}

/** Ein Dokument als Markdown. Listenpunkte derselben Art stehen ohne Leerzeile untereinander; Leerraum am Zeilenende fällt weg. */
export function toMarkdown(doc: BlockDoc): string {
  const parts: string[] = [];
  doc.content.forEach((block, index) => {
    const previous = doc.content[index - 1];
    const tight = previous && LIST_TYPES.has(block.type) && previous.type === block.type;
    parts.push((index === 0 ? '' : tight ? '\n' : '\n\n') + blockOut(block, doc, index));
  });
  // Leerraum am Zeilenende bedeutet in Markdown nichts (harte Umbrüche schreiben wir als `\`).
  return parts.join('').replace(/[ \t]+$/gm, '') + (parts.length ? '\n' : '');
}

/** Ein Block aus dem Kommentar - nur, wenn er die Form eines Blocks hat; geprüft wird am Server. */
function fromComment(data: string): Block | null {
  const value = decode(data) as Partial<Block> | null;
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  if (typeof value.type !== 'string' || !value.type || value.type.length > LIMITS.key) return null;
  const block: Block = { id: newId(), type: value.type };
  if (value.attrs && typeof value.attrs === 'object' && !Array.isArray(value.attrs)) block.attrs = value.attrs;
  if (Array.isArray(value.text)) {
    // Über die kurze Schreibweise neu gelesen: nur bekannte Marken, Links durch `safeHref`.
    const spans = value.text.filter((span): span is Span => Boolean(span) && typeof span === 'object' && typeof span.text === 'string');
    block.text = toSpans(toShorthand(spans).slice(0, LIMITS.chars));
  }
  return block;
}

/**
 * Markdown als Dokument. Absätze aus mehreren Zeilen werden eine Zeile (wie in Markdown), außer nach einem
 * harten Umbruch (`\` oder zwei Leerzeichen am Ende). Was nicht passt, wird Text - nie HTML.
 */
export function fromMarkdown(source: string): BlockDoc {
  const doc = emptyDoc();
  const push = (block: Block) => {
    if (doc.content.length < LIMITS.blocks) doc.content.push(block);
  };
  let paragraph: string[] = [];
  let quote: string[] | null = null;

  const flushParagraph = () => {
    if (!paragraph.length) return;
    let text = '';
    paragraph.forEach((line, i) => {
      const last = i === paragraph.length - 1;
      const slashes = /(\\+)$/.exec(line.trimEnd())?.[1].length ?? 0;
      const hard = !last && (slashes % 2 === 1 || /\S\s{2,}$/.test(line));
      const clean = hard && slashes % 2 === 1 ? line.trimEnd().slice(0, -1) : line.trimEnd();
      text += clean + (last ? '' : hard ? '\n' : ' ');
    });
    push(newBlock('paragraph', undefined, toSpans(text.slice(0, LIMITS.chars))));
    paragraph = [];
  };
  const flushQuote = () => {
    if (!quote) return;
    const lines = [...quote];
    const alert = /^\[!(\w+)\]$/.exec(lines[0]?.trim() ?? '');
    let variant = 'quote';
    if (alert && (INFO.has(alert[1].toUpperCase()) || WARNING.has(alert[1].toUpperCase()))) {
      variant = INFO.has(alert[1].toUpperCase()) ? 'info' : 'warning';
      lines.shift();
    }
    push(newBlock('quote', { variant }, toSpans(lines.join('\n').trim().slice(0, LIMITS.chars))));
    quote = null;
  };
  const flush = () => {
    flushParagraph();
    flushQuote();
  };
  const line_ = (type: string, text: string, attrs?: Record<string, unknown>) => {
    flush();
    push(newBlock(type, attrs, toSpans(unescapeStart(text.trim()).slice(0, LIMITS.chars))));
  };

  for (const raw of (source ?? '').replace(/\r\n?/g, '\n').split('\n')) {
    const line = raw.trimEnd();
    const trimmed = line.trim();
    if (!trimmed) {
      flush();
      continue;
    }
    const quoted = /^\s*>\s?(.*)$/.exec(line);
    if (quoted) {
      flushParagraph();
      (quote ??= []).push(quoted[1]);
      continue;
    }
    flushQuote();
    const comment = COMMENT.exec(trimmed);
    if (comment) {
      flush();
      const block = fromComment(comment[1]);
      if (block) push(block);
      continue;
    }
    const heading = /^(#{1,6})(?:\s+(.*))?$/.exec(trimmed);
    if (heading) {
      line_('heading', (heading[2] ?? '').replace(/\s+#+$/, ''), { level: Math.min(3, heading[1].length) });
      continue;
    }
    if (/^([-*_])(\s*\1){2,}$/.test(trimmed)) {
      flush();
      push({ id: newId(), type: 'divider' });
      continue;
    }
    const todo = /^[-*+]\s+\[([ xX])\](?:\s+(.*))?$/.exec(trimmed);
    if (todo) {
      line_('todo', todo[2] ?? '', { checked: todo[1] !== ' ' });
      continue;
    }
    const bullet = /^[-*+](?:\s+(.*))?$/.exec(trimmed);
    if (bullet) {
      line_('bullet', bullet[1] ?? '');
      continue;
    }
    const numbered = /^\d+[.)](?:\s+(.*))?$/.exec(trimmed);
    if (numbered) {
      line_('numbered', numbered[1] ?? '');
      continue;
    }
    paragraph.push(unescapeStart(raw.trimStart()));
  }
  flush();
  return doc;
}
