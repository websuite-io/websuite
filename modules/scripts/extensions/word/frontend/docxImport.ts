import JSZip from 'jszip';
import { detectVersion, headingTitle, sanitizeText } from '#modules/scripts/public/index.ts';

/**
 * A Word script, read the way it is written.
 *
 * These scripts are not free prose: the structure is already in the document,
 * carried by three things Word stores and nothing else.
 *
 *   - a short line `1. Script` in brown bold names a passage,
 *   - a list paragraph is an answer the other side can give, and its
 *     indentation level says which answer it hangs under,
 *   - grey italic is commentary - the script's own description at the top,
 *     the goal of a passage inside it.
 *
 * `#` and `{…}` already mean stage direction and blank in these documents, so
 * they are carried through untouched and `scriptMarkup.ts` reads them later.
 *
 * The output is deliberately *text* in the import syntax rather than passages
 * and branches directly: `parseRawScript` already turns that text into a tree,
 * it is tested, and the paste field feeds it too. One parser, two doors.
 *
 * `mammoth` would be the obvious library and is the wrong one: it produces
 * HTML and throws away exactly the two things everything here depends on -
 * the list level and the colour.
 */

export interface DocxImport {
  /** Text in the import syntax, ready for `parseImport`. */
  outline: string;
  /** From the heading paragraph at the top, version included. */
  title?: string;
  /** Read out of the title - `Beispiel-Skript - V1.2 (beta)` → `1.2-beta`. */
  version?: string;
  /** The grey italic lines that belong to the script rather than a passage. */
  description?: string;
  /** Section title (`1. Script`) → what that passage is meant to achieve. */
  goals: Record<string, string>;
}

/** A pasted Word file is usually a few dozen kilobytes; a hundred times that
 *  is a different kind of document and not worth loading into memory. */
const MAX_BYTES = 5 * 1024 * 1024;

/** Word's own grey. Other editors land a few shades off, so near enough
 *  counts: equal channels in the middle of the range is a grey. */
function isGrey(color: string): boolean {
  const hex = /^#?([0-9a-f]{6})$/i.exec(color.trim());
  if (!hex) return false;
  const r = parseInt(hex[1].slice(0, 2), 16);
  const g = parseInt(hex[1].slice(2, 4), 16);
  const b = parseInt(hex[1].slice(4, 6), 16);
  if (Math.abs(r - g) > 16 || Math.abs(g - b) > 16 || Math.abs(r - b) > 16) return false;
  return r >= 0x55 && r <= 0xbb;
}

/* ------------------------------------------------------------------ XML --- */

/**
 * Elements are matched by their local name rather than by `w:p`.
 *
 * Word always writes the `w:` prefix, but the prefix is not the namespace -
 * a document produced by another tool may bind the same namespace to another
 * letter, and then every lookup by qualified name silently finds nothing.
 */
function local(node: Node): string {
  return (node as Element).localName ?? (node as Element).nodeName?.replace(/^.*:/, '') ?? '';
}

function elements(parent: Node): Element[] {
  const out: Element[] = [];
  for (let node = parent.firstChild; node; node = node.nextSibling) {
    if (node.nodeType === 1) out.push(node as Element);
  }
  return out;
}

function child(parent: Node | null | undefined, name: string): Element | null {
  if (!parent) return null;
  for (const element of elements(parent)) {
    if (local(element) === name) return element;
  }
  return null;
}

/** `w:val` by local name, for the same reason element lookup goes by it. */
function attr(element: Element | null | undefined, name: string): string | null {
  if (!element) return null;
  const attributes = element.attributes;
  for (let i = 0; i < attributes.length; i++) {
    const item = attributes[i];
    const localName = item.localName ?? item.name.replace(/^.*:/, '');
    if (localName === name) return item.value;
  }
  return null;
}

/** `<w:i/>` means italic; `<w:i w:val="0"/>` means explicitly not. */
function isOn(element: Element | null): boolean {
  if (!element) return false;
  const value = attr(element, 'val');
  return value === null || !['0', 'false', 'off'].includes(value.toLowerCase());
}

async function parseXml(xml: string): Promise<Document> {
  const Parser =
    typeof DOMParser !== 'undefined'
      ? DOMParser
      : // Node has no DOMParser, and the tests run there. The import is
        // dynamic so the browser bundle never loads it.
        ((await import('@xmldom/xmldom')).DOMParser as unknown as typeof DOMParser);

  const doc = new Parser().parseFromString(xml, 'application/xml');
  // A browser reports a broken document by handing back one whose root is
  // `<parsererror>` instead of throwing, so the check has to be explicit.
  if (!doc?.documentElement || local(doc.documentElement) === 'parsererror') {
    throw new Error('unreadable xml');
  }
  return doc;
}

/* ------------------------------------------------------------ paragraphs --- */

interface Run {
  text: string;
  italic: boolean;
  color: string;
}

interface Paragraph {
  text: string;
  /** Resolved style name in lower case - `heading 3`, `list paragraph`. */
  style: string;
  /** Has `w:numPr`: a bullet or a number, which here means an answer. */
  list: boolean;
  /** `w:ilvl` - how deep the answer hangs. */
  level: number;
  /** Every run that carries text is grey and italic: this is commentary. */
  grey: boolean;
  /** Ids of Word comments anchored in this paragraph. */
  comments: string[];
}

/**
 * The text of a run or paragraph, in document order.
 *
 * `w:rPr` and `w:pPr` are skipped whole rather than filtered afterwards -
 * they contain a `w:tab` of their own (the tab stops), which would otherwise
 * appear in the middle of the sentence.
 */
function collectText(node: Node): string {
  let out = '';
  for (const element of elements(node)) {
    const name = local(element);
    if (name === 'rPr' || name === 'pPr' || name === 'delText' || name === 'instrText') continue;
    if (name === 't') {
      out += element.textContent ?? '';
      continue;
    }
    if (name === 'tab') {
      out += '\t';
      continue;
    }
    if (name === 'br' || name === 'cr') {
      out += '\n';
      continue;
    }
    out += collectText(element);
  }
  return out;
}

function runsOf(paragraph: Element): Run[] {
  const out: Run[] = [];
  const walk = (node: Node) => {
    for (const element of elements(node)) {
      const name = local(element);
      if (name === 'pPr') continue;
      if (name === 'r') {
        const rPr = child(element, 'rPr');
        out.push({
          text: collectText(element),
          italic: isOn(child(rPr, 'i')),
          color: attr(child(rPr, 'color'), 'val') ?? ''
        });
        continue;
      }
      walk(element);
    }
  };
  walk(paragraph);
  return out;
}

/**
 * The ids of the Word comments anchored in a paragraph.
 *
 * Collected apart from the runs because Word puts `w:commentRangeEnd` directly
 * under the paragraph and only `w:commentReference` inside a run - reading the
 * runs alone would find some documents' comments and not others'.
 */
function commentIdsOf(node: Node, out: string[] = []): string[] {
  for (const element of elements(node)) {
    const name = local(element);
    if (name === 'pPr' || name === 'rPr') continue;
    if (name === 'commentReference' || name === 'commentRangeEnd') {
      const id = attr(element, 'id');
      if (id && !out.includes(id)) out.push(id);
      continue;
    }
    commentIdsOf(element, out);
  }
  return out;
}

function readParagraph(paragraph: Element, styleNames: Map<string, string>): Paragraph {
  const pPr = child(paragraph, 'pPr');
  const styleId = attr(child(pPr, 'pStyle'), 'val') ?? '';
  const numPr = child(pPr, 'numPr');
  const runs = runsOf(paragraph);
  const speaking = runs.filter((run) => run.text.trim().length > 0);

  return {
    text: runs.map((run) => run.text).join(''),
    style: (styleNames.get(styleId) ?? styleId).toLowerCase(),
    list: numPr !== null,
    level: Number(attr(child(numPr, 'ilvl'), 'val') ?? '0') || 0,
    grey: speaking.length > 0 && speaking.every((run) => run.italic && isGrey(run.color)),
    comments: commentIdsOf(paragraph)
  };
}

/** Cells are read row by row as plain lines; a table in these scripts is a
 *  layout choice, never data. */
function paragraphsOf(node: Node, styleNames: Map<string, string>): Paragraph[] {
  const out: Paragraph[] = [];
  for (const element of elements(node)) {
    const name = local(element);
    if (name === 'p') out.push(readParagraph(element, styleNames));
    else if (name === 'tbl' || name === 'tr' || name === 'tc' || name === 'sdt' || name === 'sdtContent') {
      out.push(...paragraphsOf(element, styleNames));
    }
  }
  return out;
}

/* ---------------------------------------------------------------- items --- */

type Item =
  | { kind: 'title'; text: string }
  | { kind: 'heading'; text: string }
  | { kind: 'grey'; text: string }
  | { kind: 'answer'; text: string; level: number }
  | { kind: 'text'; text: string }
  | { kind: 'blank' };

const HEADING_STYLE = /^(heading\s*\d*|title|überschrift\s*\d*)$/;

function toItems(paragraphs: Paragraph[], comments: Map<string, string>): Item[] {
  const items: Item[] = [];
  /** Only the very first paragraph can be the script's own name. A `1. Script`
   *  further down may carry a heading style too, and it is still a passage. */
  let first = true;

  for (const paragraph of paragraphs) {
    const annotated = paragraph.comments
      .map((id) => comments.get(id))
      .filter((text): text is string => Boolean(text?.trim()))
      // A comment in Word is a remark to the reader, which is exactly what a
      // stage direction is here - so it becomes one. A `#` inside it would end
      // the direction early, so it goes.
      .map((text) => ` # ${text.replace(/#/g, '').replace(/\s+/g, ' ').trim()} #`)
      .join('');

    const text = (paragraph.text + annotated).replace(/[ \t]+$/g, '');

    if (!text.trim()) {
      // An empty bullet is a leftover from editing, not an answer - and not a
      // paragraph break either, so it leaves no trace at all.
      if (!paragraph.list) items.push({ kind: 'blank' });
      continue;
    }

    const wasFirst = first;
    first = false;

    if (!paragraph.list) {
      // The title is checked before the heading pattern, because a file called
      // "2 Entscheider-Script" reads as a numbered heading and is not one.
      if (wasFirst && HEADING_STYLE.test(paragraph.style)) {
        items.push({ kind: 'title', text: text.trim() });
        continue;
      }
      const heading = headingTitle(text.trim());
      if (heading) {
        items.push({ kind: 'heading', text: heading });
        continue;
      }
      if (paragraph.grey) {
        items.push({ kind: 'grey', text: text.trim() });
        continue;
      }
      items.push({ kind: 'text', text });
      continue;
    }

    items.push({ kind: 'answer', text: text.trim(), level: Math.max(0, paragraph.level) });
  }

  return items;
}

/* -------------------------------------------------------------- assembly --- */

const IMPLICIT_HEADING = '1. Skript';

/** Two spaces for the first answer level, four more for each one below it -
 *  the indentation `parseRawScript` reads as nesting. */
function answerIndent(level: number): number {
  return 2 + 4 * level;
}

/** A heading while its paragraphs are still arriving. */
interface OpenSection {
  title: string;
  /** Index of its heading line, so an empty section can be taken back out. */
  at: number;
  goal: string[];
  content: boolean;
}

interface Assembled {
  outline: string;
  description: string;
  goals: Record<string, string>;
}

function assemble(items: Item[]): Assembled {
  /**
   * Whether the text needs passages at all.
   *
   * A document with headings obviously does, and one that starts straight into
   * a list needs one invented or the answers have nothing to hang under. A
   * document with neither - plain paragraphs, the way a script is pasted in -
   * needs none: `parseRawScript` splits those on the blank lines, and a
   * heading here would name a passage nobody named.
   */
  const needsSections = items.some((item) => item.kind === 'heading' || item.kind === 'answer');

  const lines: string[] = [];
  const descriptions: string[] = [];
  const goals: Record<string, string> = {};

  /**
   * The heading currently being filled, the answer level inside it, and
   * whether it has anything but a goal.
   *
   * Held in an object rather than in three `let`s because everything below
   * writes them from a closure, and TypeScript's flow analysis does not follow
   * an assignment across that boundary - it would read `section` as forever
   * null.
   */
  const open: { section: OpenSection | null; level: number | null; blank: boolean } = {
    section: null,
    level: null,
    blank: false
  };

  const push = (line: string) => {
    if (open.blank && lines.length > 0) lines.push('');
    open.blank = false;
    lines.push(line);
  };

  /** Every line of a paragraph gets the same indentation: a continuation line
   *  flush left would pop the stack and land back in the heading's passage. */
  const pushBlock = (text: string, indent: number) => {
    const prefix = ' '.repeat(indent);
    const parts = text.split('\n').map((part) => part.replace(/^[ \t]+/, '').trimEnd());
    for (const part of parts) push(part ? prefix + part : '');
  };

  /** Where ordinary text belongs: at the margin in a heading, one step in
   *  under an answer. */
  const textIndent = () => (open.level === null ? 0 : answerIndent(open.level) + 4);

  const closeSection = () => {
    const section = open.section;
    if (!section) return;
    const goal = section.goal.join('\n').trim();
    if (!section.content) {
      // Drop the heading line again and keep what it said with the script.
      lines.splice(section.at, lines.length - section.at);
      if (goal) descriptions.push(goal);
    } else if (goal) {
      goals[section.title] = goal;
    }
    open.section = null;
  };

  const openSection = (title: string) => {
    closeSection();
    open.blank = lines.length > 0;
    push(title);
    open.section = { title, at: lines.length - 1, goal: [], content: false };
    open.level = null;
  };

  const ensureSection = () => {
    if (!open.section) openSection(IMPLICIT_HEADING);
  };

  for (const item of items) {
    switch (item.kind) {
      case 'title':
        break;

      case 'heading':
        openSection(item.text);
        break;

      case 'grey':
        // Before the first passage it describes the script; inside one, and
        // only before its answers begin, it is that passage's goal.
        if (open.section && open.level === null) open.section.goal.push(item.text);
        else if (!open.section) descriptions.push(item.text);
        else {
          open.section.content = true;
          pushBlock(item.text, textIndent());
        }
        break;

      case 'answer':
        ensureSection();
        open.section!.content = true;
        open.level = item.level;
        pushBlock(`- ${item.text}`, answerIndent(item.level));
        break;

      case 'text':
        if (needsSections) ensureSection();
        if (open.section) open.section.content = true;
        pushBlock(item.text, textIndent());
        break;

      case 'blank':
        open.blank = lines.length > 0;
        break;
    }
  }
  closeSection();

  return {
    outline: lines.join('\n').trim(),
    description: descriptions.join('\n').trim(),
    goals
  };
}

/* ------------------------------------------------------------------ door --- */

function looksLikeOldDoc(buf: ArrayBuffer): boolean {
  const head = new Uint8Array(buf.slice(0, 8));
  // The OLE2 container every .doc, .xls and .ppt before 2007 is wrapped in.
  return head[0] === 0xd0 && head[1] === 0xcf && head[2] === 0x11 && head[3] === 0xe0;
}

async function styleNamesOf(zip: JSZip): Promise<Map<string, string>> {
  const names = new Map<string, string>();
  const file = zip.file('word/styles.xml');
  if (!file) return names;

  try {
    const doc = await parseXml(await file.async('string'));
    const root = doc.documentElement;
    if (!root) return names;
    for (const style of elements(root)) {
      if (local(style) !== 'style') continue;
      const id = attr(style, 'styleId');
      const name = attr(child(style, 'name'), 'val');
      if (id && name) names.set(id, name);
    }
  } catch {
    // Without the names only the title paragraph is less certain; everything
    // structural comes from the numbering and the text itself.
  }
  return names;
}

async function commentsOf(zip: JSZip): Promise<Map<string, string>> {
  const out = new Map<string, string>();
  const file = zip.file('word/comments.xml');
  if (!file) return out;

  try {
    const doc = await parseXml(await file.async('string'));
    const root = doc.documentElement;
    if (!root) return out;
    for (const comment of elements(root)) {
      if (local(comment) !== 'comment') continue;
      const id = attr(comment, 'id');
      if (!id) continue;
      const text = paragraphsOf(comment, new Map())
        .map((paragraph) => paragraph.text.trim())
        .filter(Boolean)
        .join(' ');
      if (text) out.set(id, text);
    }
  } catch {
    // Comments are an extra, never the structure.
  }
  return out;
}

export async function docxToOutline(buf: ArrayBuffer): Promise<DocxImport> {
  if (buf.byteLength > MAX_BYTES) {
    // Ein Schluessel fuer t() - uebersetzt wird beim Anzeigen (`vars` fuer die Zahl).
    throw Object.assign(new Error('scripts.word.err.tooLarge'), { vars: { mb: Math.round(MAX_BYTES / (1024 * 1024)) } });
  }
  if (looksLikeOldDoc(buf)) {
    throw new Error('scripts.word.err.oldFormat');
  }

  let zip: JSZip;
  try {
    zip = await JSZip.loadAsync(buf);
  } catch {
    throw new Error('scripts.word.err.unreadable');
  }

  const documentFile = zip.file('word/document.xml');
  if (!documentFile) {
    throw new Error('scripts.word.err.noDocument');
  }

  const styleNames = await styleNamesOf(zip);
  const comments = await commentsOf(zip);

  let body: Element | null = null;
  try {
    const doc = await parseXml(await documentFile.async('string'));
    body = child(doc.documentElement, 'body');
  } catch {
    throw new Error('scripts.word.err.damaged');
  }
  if (!body) {
    throw new Error('scripts.word.err.empty');
  }

  const paragraphs = paragraphsOf(body, styleNames).map((paragraph) => ({
    ...paragraph,
    text: sanitizeText(paragraph.text)
  }));

  const items = toItems(paragraphs, comments);
  const { outline, description, goals } = assemble(items);
  const title = items.find((item) => item.kind === 'title')?.text;

  return {
    outline,
    title: title || undefined,
    version: title ? detectVersion(title) : undefined,
    description: description || undefined,
    goals
  };
}
