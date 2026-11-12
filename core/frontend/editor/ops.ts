/**
 * Was der Blockeditor mit einem Dokument tut - ohne Svelte, damit es Vitest prüft. Jede Funktion gibt ein
 * neues Dokument zurück und lässt das alte, wie es ist (der Verlauf hält Schnappschüsse).
 */

import { reorder } from '#core/design/reorder.ts';
import { toShorthand } from './inline.ts';
import { LIMITS, newBlock, type Block, type BlockDoc, type Span } from './schema.ts';

/** Arten, bei denen Enter einen Block derselben Art beginnt (wie eine Liste weiterschreiben). */
const CONTINUES = new Set(['bullet', 'numbered', 'todo']);

export function indexOf(doc: BlockDoc, id: string): number {
  return doc.content.findIndex((block) => block.id === id);
}

function replace(doc: BlockDoc, content: Block[]): BlockDoc {
  return { ...doc, content };
}

export function update(doc: BlockDoc, id: string, patch: Partial<Block>): BlockDoc {
  return replace(doc, doc.content.map((block) => (block.id === id ? { ...block, ...patch, id } : block)));
}

/** Einen Block hinter `id` einfügen (ohne `id`: am Ende). Über der Grenze passiert nichts. */
export function insertAfter(doc: BlockDoc, id: string | null, block: Block): BlockDoc {
  if (doc.content.length >= LIMITS.blocks) return doc;
  const at = id === null ? doc.content.length : indexOf(doc, id) + 1;
  const content = [...doc.content];
  content.splice(at, 0, block);
  return replace(doc, content);
}

/** Blöcke an Stelle `index` einfügen (Ablegen aus der Palette, Dateien). Was über die Grenze ginge, fällt weg. */
export function insertAt(doc: BlockDoc, index: number, blocks: Block[]): BlockDoc {
  const room = Math.max(0, LIMITS.blocks - doc.content.length);
  if (!room || !blocks.length) return doc;
  const at = Math.min(Math.max(0, index), doc.content.length);
  const content = [...doc.content];
  content.splice(at, 0, ...blocks.slice(0, room));
  return replace(doc, content);
}

export function remove(doc: BlockDoc, id: string): BlockDoc {
  return replace(doc, doc.content.filter((block) => block.id !== id));
}

export function move(doc: BlockDoc, from: number, to: number): BlockDoc {
  return replace(doc, reorder(doc.content, from, to));
}

/**
 * Enter: der Block behält `before`, dahinter kommt ein neuer mit `after`. In einer leeren Liste wird der
 * Punkt stattdessen ein Absatz (so endet eine Liste). Gibt das Dokument und den Block für den Cursor zurück.
 */
export function split(doc: BlockDoc, id: string, before: Span[], after: Span[]): { doc: BlockDoc; focus: string } {
  const block = doc.content[indexOf(doc, id)];
  if (!block) return { doc, focus: id };
  if (CONTINUES.has(block.type) && !before.length && !after.length) {
    return { doc: update(doc, id, { type: 'paragraph', attrs: undefined, text: [] }), focus: id };
  }
  const type = CONTINUES.has(block.type) ? block.type : 'paragraph';
  const next = newBlock(type, type === 'todo' ? { checked: false } : undefined, after);
  const kept = update(doc, id, { text: before });
  const result = insertAfter(kept, id, next);
  return result === kept ? { doc, focus: id } : { doc: result, focus: next.id };
}

/**
 * Backspace am Anfang: der Text kommt an den vorigen Block, wenn der Text hat. Ein leerer Block ohne
 * Vorgänger mit Text wird nur gelöscht, wenn es einen anderen gibt. `offset` ist die Stelle in der kurzen
 * Schreibweise des vorigen Blocks, an der der Cursor landet.
 */
export function mergeBackward(
  doc: BlockDoc,
  id: string,
  hasText: (type: string) => boolean
): { doc: BlockDoc; focus: string; offset: number } | null {
  const at = indexOf(doc, id);
  if (at <= 0) return null;
  const block = doc.content[at];
  const previous = doc.content[at - 1];
  if (!hasText(previous.type)) {
    if (block.text?.length) return null;
    return { doc: remove(doc, id), focus: previous.id, offset: 0 };
  }
  const offset = toShorthand(previous.text).length;
  const merged = update(doc, previous.id, { text: [...(previous.text ?? []), ...(block.text ?? [])] });
  return { doc: remove(merged, id), focus: previous.id, offset };
}

/** Die Art eines Blocks ändern (aus dem `/`-Menü auf einem leeren Block); der Text bleibt. */
export function changeType(doc: BlockDoc, id: string, type: string, attrs?: Record<string, unknown>, text = true): BlockDoc {
  const block = doc.content[indexOf(doc, id)];
  if (!block) return doc;
  return update(doc, id, { type, attrs, text: text ? (block.text ?? []) : undefined });
}

/** Die Nummer eines Punkts in einer nummerierten Liste (zählt die direkt davor). */
export function listNumber(doc: BlockDoc, index: number): number {
  let n = 1;
  for (let i = index - 1; i >= 0 && doc.content[i].type === 'numbered'; i--) n++;
  return n;
}

/**
 * Mehrere Blöcke einfügen, wo der Cursor in Block `id` steht: der Text davor bleibt im Block (ein eingefügter
 * Absatz am Anfang hängt sich an), die Blöcke kommen dahinter, der Text danach hängt am letzten eingefügten
 * Block mit Text (sonst ein neuer Absatz). Ein leerer Absatz, in dem der Cursor stand, verschwindet.
 * Zurück kommen das Dokument und wo der Cursor landet (Ende des eingefügten Texts).
 */
export function pasteBlocks(
  doc: BlockDoc,
  id: string,
  before: Span[],
  pasted: Block[],
  after: Span[],
  hasText: (type: string) => boolean
): { doc: BlockDoc; focus: string; offset: number } {
  const at = indexOf(doc, id);
  const current = doc.content[at];
  if (!current || !pasted.length) return { doc, focus: id, offset: toShorthand(before).length };
  const rest = pasted.map((block) => ({ ...block, ...(block.text ? { text: [...block.text] } : {}) }));
  const head: Block = { ...current, text: [...before] };
  if (rest[0].type === 'paragraph' && hasText(current.type)) head.text = [...before, ...(rest.shift()!.text ?? [])];
  const out: Block[] = head.text?.length || current.type !== 'paragraph' ? [head] : [];
  out.push(...rest);
  const last = [...out].reverse().find((block) => hasText(block.type)) ?? null;
  const lastIsEnd = last !== null && out.at(-1) === last;
  let focus = out.at(-1)?.id ?? id;
  let offset = 0;
  if (last && lastIsEnd) {
    offset = toShorthand(last.text).length;
    last.text = [...(last.text ?? []), ...after];
    focus = last.id;
  } else if (after.length || !out.length) {
    const tail = newBlock('paragraph', undefined, after);
    out.push(tail);
    focus = tail.id;
  }
  const content = [...doc.content];
  const room = LIMITS.blocks - (content.length - 1);
  content.splice(at, 1, ...out.slice(0, Math.max(1, room)));
  if (!content.some((block) => block.id === focus)) focus = content[Math.min(at, content.length - 1)].id;
  return { doc: replace(doc, content), focus, offset };
}
