import type { ScriptSection } from '#modules/scripts/frontend/types.ts';

/**
 * Moving passages around.
 *
 * The editor used to offer none of this: a passage went at the end, and
 * putting one between two others meant moving the texts up by hand, one
 * textarea at a time. The arithmetic behind "insert here" and "move up" is
 * small but easy to get subtly wrong - an off-by-one shows as a passage that
 * quietly swaps with its neighbour - so it lives here rather than inline in
 * the page, where it can be tested.
 */

/** A passage at `index`, everything from there on pushed down. */
export function insertAt<T>(items: T[], item: T, index: number): T[] {
  const at = Math.max(0, Math.min(index, items.length));
  return [...items.slice(0, at), item, ...items.slice(at)];
}

/**
 * Moves one passage to another place in the list.
 *
 * `to` is read as the position in the list *after* the move, which is what
 * both a drop target and an up/down button mean - not the index in the list
 * with the item still in it.
 */
export function moveTo<T>(items: T[], from: number, to: number): T[] {
  if (from === to || from < 0 || from >= items.length) return items;

  const next = [...items];
  const [moved] = next.splice(from, 1);
  next.splice(Math.max(0, Math.min(to, next.length)), 0, moved);
  return next;
}

type Ordered = Pick<ScriptSection, 'id' | 'section_order'>;

/** `section_order` following the list again, 1-based as everywhere else. */
export function renumber<T extends Ordered>(items: T[]): T[] {
  return items.map((item, index) =>
    item.section_order === index + 1 ? item : { ...item, section_order: index + 1 }
  );
}

/**
 * Which rows actually need writing.
 *
 * Moving one passage by one place changes two rows, not the whole script -
 * and a script of forty passages should not mean forty requests.
 */
export function changedOrder<T extends Ordered>(before: T[], after: T[]): T[] {
  const previous = new Map(before.map((item) => [item.id, item.section_order]));
  return after.filter((item) => previous.get(item.id) !== item.section_order);
}

/**
 * Splits a passage's text in two at a character offset.
 *
 * Returns null when either half would be empty - splitting off nothing is
 * not a split, and the caller should do nothing rather than create a blank
 * passage.
 */
export function splitText(text: string, at: number): { head: string; tail: string } | null {
  const head = text.slice(0, at).trim();
  const tail = text.slice(at).trim();
  if (!head || !tail) return null;
  return { head, tail };
}
