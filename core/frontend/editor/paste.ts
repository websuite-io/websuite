/**
 * Einfügen in den Blockeditor - HTML aus der Zwischenablage wird Blöcke, **nie DOM**.
 *
 * Der Browser liest das HTML mit `DOMParser` (ein Dokument ohne Fenster: keine Skripte, keine Bilder), hier
 * wird es nach einer festen Liste gelesen: Absatz, Überschrift, Liste (mit Häkchen: Checkliste), Zitat,
 * Trennlinie, fett, kursiv, Code, Link. Alles andere wird Text oder fällt weg (Skripte, Stile, Bilder,
 * Rahmen). Links gehen durch `safeHref`; was nicht darf, bleibt Text.
 *
 * Gelesen wird über `HtmlNode`, nicht über das DOM selbst - so prüft Vitest es ohne Browser.
 */

import { safeHref } from '#core/design/safeHref.ts';
import { toShorthand, toSpans } from './inline.ts';
import { LIMITS, newBlock, type Block, type Mark, type Span } from './schema.ts';

/** Was von einem DOM-Knoten gebraucht wird. */
export interface HtmlNode {
  nodeType: number;
  nodeName: string;
  nodeValue?: string | null;
  childNodes: ArrayLike<HtmlNode>;
  getAttribute?: (name: string) => string | null;
}

const TEXT = 3;
const ELEMENT = 1;
/** Höchstens so viele Knoten - eine riesige Seite in der Zwischenablage legt den Editor nicht lahm. */
export const MAX_NODES = 20_000;

const SKIP = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'HEAD', 'TITLE', 'META', 'LINK', 'NOSCRIPT', 'IFRAME', 'OBJECT', 'EMBED', 'SVG', 'MATH', 'IMG', 'PICTURE', 'VIDEO', 'AUDIO', 'CANVAS', 'BUTTON', 'SELECT', 'TEXTAREA']);
const BLOCKS = new Set(['P', 'DIV', 'SECTION', 'ARTICLE', 'HEADER', 'FOOTER', 'MAIN', 'ASIDE', 'NAV', 'FIGURE', 'FIGCAPTION', 'TABLE', 'TR', 'DL', 'DT', 'DD', 'ADDRESS', 'H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'LI', 'BLOCKQUOTE', 'PRE', 'HR', 'UL', 'OL']);
const BOLD = new Set(['B', 'STRONG']);
const ITALIC = new Set(['I', 'EM', 'CITE', 'DFN']);
const CODE = new Set(['CODE', 'KBD', 'SAMP', 'TT']);

type Style = { marks: Mark[]; href?: string };

function attr(node: HtmlNode, name: string): string {
  return node.getAttribute?.(name) ?? '';
}

/** Fett und kursiv aus `style` (Google Docs, Word): `font-weight: 700`, `font-style: italic`. */
function styleMarks(node: HtmlNode, name: string, marks: Mark[]): Mark[] {
  const style = attr(node, 'style').toLowerCase();
  let next = [...marks];
  const weight = /font-weight\s*:\s*(\w+)/.exec(style)?.[1];
  if (BOLD.has(name) && !(weight === 'normal' || (weight && Number(weight) < 600))) next.push('bold');
  else if (weight && (weight === 'bold' || weight === 'bolder' || Number(weight) >= 600)) next.push('bold');
  if (ITALIC.has(name) || /font-style\s*:\s*italic/.test(style)) next.push('italic');
  if (CODE.has(name)) next.push('code');
  next = [...new Set(next)];
  return next;
}

/** HTML → Blöcke. `root` ist meist `document.body` aus `DOMParser`. */
export function htmlToBlocks(root: HtmlNode): Block[] {
  const blocks: Block[] = [];
  let spans: Span[] = [];
  let seen = 0;
  /** Welche Art der Text gerade bekommt - ein `<p>` im Listenpunkt bleibt Listenpunkt. */
  let pending: { type: string; attrs?: Record<string, unknown> } = { type: 'paragraph' };

  const push = (block: Block) => {
    if (blocks.length < LIMITS.blocks) blocks.push(block);
  };

  const flush = () => {
    // Über die kurze Schreibweise: bekannte Marken, zusammengefasst, Links noch einmal durch `safeHref`.
    const text = toSpans(toShorthand(trim(spans)).slice(0, LIMITS.chars));
    spans = [];
    if (text.length) push(newBlock(pending.type, pending.attrs, text));
  };

  /** Ein Rahmen (Listenpunkt, Überschrift, Zitat): was darin steht, bekommt seine Art. */
  const within = (next: typeof pending, inner: () => void) => {
    flush();
    const saved = pending;
    pending = next;
    inner();
    flush();
    pending = saved;
  };

  const add = (text: string, style: Style, pre: boolean) => {
    const value = pre ? text : text.replace(/\s+/g, ' ');
    if (!value) return;
    spans.push({ text: value, ...(style.marks.length ? { marks: style.marks } : {}), ...(style.href ? { href: style.href } : {}) });
  };

  /** `list`: in welcher Liste wir stehen; `quote`: in einem Zitat werden innere Blöcke Zeilen. */
  const walk = (node: HtmlNode, style: Style, ctx: { list?: 'bullet' | 'numbered'; quote?: boolean; pre?: boolean }) => {
    if (++seen > MAX_NODES) return;
    if (node.nodeType === TEXT) return add(node.nodeValue ?? '', style, Boolean(ctx.pre));
    if (node.nodeType !== ELEMENT) return;
    const name = node.nodeName.toUpperCase();
    if (SKIP.has(name) || name === 'INPUT') return;
    if (name === 'BR') return add('\n', style, true);

    const children = (next: Style, nextCtx = ctx) => {
      for (const child of Array.from(node.childNodes)) walk(child, next, nextCtx);
    };

    if (name === 'A') {
      const href = style.href ? undefined : safeHref(attr(node, 'href'));
      return children(href ? { marks: [...new Set([...style.marks, 'link' as Mark])], href } : style);
    }
    if (!BLOCKS.has(name)) return children({ ...style, marks: styleMarks(node, name, style.marks) });

    if (ctx.quote) {
      // Im Zitat: jeder innere Block eine Zeile.
      if (spans.length && !spans.at(-1)!.text.endsWith('\n')) add('\n', style, true);
      if (name !== 'HR') children(style, { ...ctx, pre: ctx.pre || name === 'PRE' });
      return;
    }
    if (name === 'HR') {
      flush();
      const divider = newBlock('divider');
      delete divider.text;
      return push(divider);
    }
    if (name === 'UL' || name === 'OL') {
      flush();
      return children(style, { ...ctx, list: name === 'OL' ? 'numbered' : 'bullet' });
    }
    if (name === 'BLOCKQUOTE') return within({ type: 'quote', attrs: { variant: 'quote' } }, () => children(style, { ...ctx, quote: true }));
    if (name === 'LI') {
      const box = findCheckbox(node);
      return within(box ? { type: 'todo', attrs: { checked: box.checked } } : { type: ctx.list ?? 'bullet' }, () => children(style));
    }
    const heading = /^H([1-6])$/.exec(name);
    if (heading) return within({ type: 'heading', attrs: { level: Math.min(3, Number(heading[1])) } }, () => children(style));
    if (name === 'PRE') {
      return within({ type: 'paragraph' }, () => children({ ...style, marks: [...new Set([...style.marks, 'code' as Mark])] }, { ...ctx, pre: true }));
    }
    flush();
    children(style);
    flush();
  };

  for (const child of Array.from(root.childNodes)) walk(child, { marks: [] }, {});
  flush();
  return blocks;
}

/** Ein Häkchen direkt im Listenpunkt (GitHub, Notion): `<input type="checkbox" checked>`. */
function findCheckbox(node: HtmlNode): { checked: boolean } | null {
  for (const child of Array.from(node.childNodes)) {
    if (child.nodeType !== ELEMENT) continue;
    const name = child.nodeName.toUpperCase();
    if (name === 'INPUT' && attr(child, 'type').toLowerCase() === 'checkbox') return { checked: child.getAttribute?.('checked') !== null };
    if (name === 'P' || name === 'SPAN' || name === 'LABEL') {
      const inner = findCheckbox(child);
      if (inner) return inner;
    }
  }
  return null;
}

/** Leerraum an den Rändern eines Blocks weg (zwischen Abschnitten bleibt er). */
function trim(spans: Span[]): Span[] {
  const out = spans.map((span) => ({ ...span }));
  while (out.length && !(out[0].text = out[0].text.replace(/^[ \t]+/, '').replace(/^\n+/, ''))) out.shift();
  while (out.length && !(out.at(-1)!.text = out.at(-1)!.text.replace(/\s+$/, ''))) out.pop();
  return out;
}
