/**
 * Text eines Blocks als kurze Schreibweise und zurück - so wird im ersten Wurf formatiert, in einem
 * `<textarea>` statt mit `contenteditable` (`docs/roadmap/v1-3-2/blockeditor.md`).
 *
 * `**fett**`, `*kursiv*`, `` `code` `` und `[Text](https://…)`; `\` schützt das nächste Zeichen. Links gehen
 * durch `safeHref` - ein Link, der nicht darf, bleibt Text. Nie HTML: heraus kommen nur Abschnitte.
 */

import { safeHref } from '#core/design/safeHref.ts';
import type { Mark, Span } from './schema.ts';

const SPECIAL = '\\*`[]()';
/** Geschützte Zeichen werden beim Lesen zu Zeichen aus dem privaten Bereich, damit kein Muster sie sieht. */
const SHIELD = 0xe000;

const PATTERN =
  /(`[^`]+`)|(\*\*(?=\S)([\s\S]+?)(?<=\S)\*\*(?!\*))|(\*(?=[^\s*])([\s\S]+?)(?<=[^\s*])\*)|(\[([^\]]+)\]\(([^)\s]+)\))/g;

function shield(text: string): string {
  // eslint-disable-next-line no-control-regex
  return text.replace(/[-]/g, '').replace(/\\([\\*`[\]()])/g, (_, c: string) => String.fromCharCode(SHIELD + SPECIAL.indexOf(c)));
}

function unshield(text: string, keepBackslash = false): string {
  return text.replace(/[-]/g, (c) => (keepBackslash ? '\\' : '') + SPECIAL[c.charCodeAt(0) - SHIELD]);
}

function sameStyle(a: Span, b: Span): boolean {
  return (a.marks ?? []).join() === (b.marks ?? []).join() && a.href === b.href;
}

function span(text: string, marks: Mark[], href?: string): Span {
  const ordered = (['bold', 'italic', 'code', 'link'] as const).filter((mark) => marks.includes(mark));
  return { text, ...(ordered.length ? { marks: ordered } : {}), ...(href ? { href } : {}) };
}

function parse(text: string, marks: Mark[], href: string | undefined, out: Span[]): void {
  let last = 0;
  for (const match of text.matchAll(PATTERN)) {
    const at = match.index ?? 0;
    if (at > last) out.push(span(unshield(text.slice(last, at)), marks, href));
    if (match[1]) out.push(span(unshield(match[1].slice(1, -1), true), [...marks, 'code'], href));
    else if (match[2]) parse(match[3], [...marks, 'bold'], href, out);
    else if (match[4]) parse(match[5], [...marks, 'italic'], href, out);
    else {
      const target = safeHref(unshield(match[8]));
      if (target && !href) parse(match[7], [...marks, 'link'], target, out);
      else out.push(span(unshield(match[0]), marks, href));
    }
    last = at + match[0].length;
  }
  if (last < text.length) out.push(span(unshield(text.slice(last)), marks, href));
}

/** Kurze Schreibweise → Abschnitte; benachbarte mit gleicher Auszeichnung zusammen, leere fallen weg. */
export function toSpans(text: string): Span[] {
  const out: Span[] = [];
  parse(shield(text ?? ''), [], undefined, out);
  const merged: Span[] = [];
  for (const item of out) {
    if (!item.text) continue;
    const previous = merged.at(-1);
    if (previous && sameStyle(previous, item)) previous.text += item.text;
    else merged.push({ ...item });
  }
  return merged;
}

function escape(text: string): string {
  return text.replace(/[\\*`[\]()]/g, (c) => `\\${c}`);
}

function plain(item: Span): string {
  return item.marks?.includes('code') && !item.text.includes('`') ? `\`${item.text}\`` : escape(item.text);
}

/** Läufe mit derselben Marke (bei Links: demselben Ziel) gemeinsam einschließen - von außen nach innen. */
function render(spans: Span[], order: ('bold' | 'italic' | 'link')[]): string {
  const [mark, ...rest] = order;
  if (!mark) return spans.map(plain).join('');
  let out = '';
  let i = 0;
  while (i < spans.length) {
    const has = (s: Span) => (s.marks ?? []).includes(mark);
    if (!has(spans[i])) {
      let j = i;
      while (j < spans.length && !has(spans[j])) j++;
      out += render(spans.slice(i, j), rest);
      i = j;
      continue;
    }
    let j = i;
    while (j < spans.length && has(spans[j]) && (mark !== 'link' || spans[j].href === spans[i].href)) j++;
    const inner = render(spans.slice(i, j), rest);
    out += mark === 'bold' ? `**${inner}**` : mark === 'italic' ? `*${inner}*` : `[${inner}](${spans[i].href ?? ''})`;
    i = j;
  }
  return out;
}

/** Abschnitte → kurze Schreibweise zum Bearbeiten. */
export function toShorthand(spans: Span[] | undefined): string {
  return render((spans ?? []).filter((item) => item.text), ['bold', 'italic', 'link']);
}

/**
 * Wo eine Stelle im sichtbaren Text (Klick in die Vorschau) in der kurzen Schreibweise liegt: die Abschnitte
 * bis dorthin abschneiden und den gemeinsamen Anfang mit der ganzen Schreibweise nehmen - so fallen die
 * schließenden Zeichen (`**`, `](…)`) weg, die das Abschneiden anhängt.
 */
export function shorthandOffset(spans: Span[] | undefined, offset: number): number {
  const full = toShorthand(spans);
  const cut: Span[] = [];
  let left = Math.max(0, offset);
  for (const item of spans ?? []) {
    if (left <= 0) break;
    cut.push({ ...item, text: item.text.slice(0, left) });
    left -= item.text.length;
  }
  const head = toShorthand(cut);
  let i = 0;
  while (i < head.length && i < full.length && head[i] === full[i]) i++;
  return i;
}
