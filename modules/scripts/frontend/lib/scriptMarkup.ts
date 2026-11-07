import { sanitizeText } from './errorDetection';

/**
 * Two things live inside a script text that are not the script text.
 *
 *   # Dritte Person hebt ab und begrüßt dich
 *   Hallo, hier ist Max Mustermann von der Beispiel GmbH.
 *   Ich würde gerne mit {dem/der Vorname} sprechen… # 2 Sekunden Pause #
 *
 * A NOTE (`#`) is a stage direction - what happens, what to wait for, what to
 * write down afterwards. It is read by the person, never said out loud, and
 * must therefore be visible on screen but invisible to the comparison.
 *
 * A SLOT (`{…}`) is a blank to fill in - a name, a company. It is said out
 * loud, but nobody can know in advance what comes out, so it is shown as a
 * blank and never counted as a mistake while speaking.
 *
 * The rule for notes is one sentence: a note runs from `#` to the next `#` on
 * the same line, or to the end of the line if there is none. That covers both
 * a whole line of direction and a short aside in the middle of a sentence,
 * which is how these scripts are actually written.
 */

export type SegmentKind = 'speech' | 'note' | 'slot';

export interface Segment {
  kind: SegmentKind;
  /** The raw text, markers included, so it can be rendered as written. */
  text: string;
}

/** Where the line containing `from` ends. */
function lineEnd(text: string, from: number): number {
  const index = text.indexOf('\n', from);
  return index === -1 ? text.length : index;
}

export function parseMarkup(raw: string): Segment[] {
  const text = sanitizeText(raw);
  const segments: Segment[] = [];
  let buffer = '';

  const flush = () => {
    if (buffer) {
      segments.push({ kind: 'speech', text: buffer });
      buffer = '';
    }
  };

  let i = 0;
  while (i < text.length) {
    const char = text[i];
    const opener = char === '#' ? '#' : char === '{' ? '}' : null;

    if (opener !== null) {
      const stop = lineEnd(text, i);
      const closing = text.indexOf(opener, i + 1);
      // Neither kind spans a line break: an unclosed marker ends with its line
      // rather than swallowing the rest of the passage.
      const end = closing !== -1 && closing < stop ? closing + 1 : stop;

      flush();
      segments.push({ kind: char === '#' ? 'note' : 'slot', text: text.slice(i, end) });
      i = end;
      continue;
    }

    buffer += char;
    i += 1;
  }

  flush();
  return segments;
}

/** True once a text uses any of the notation - used to offer help only where
 *  it is relevant, and to keep untouched scripts looking exactly as before. */
export function hasMarkup(raw: string): boolean {
  return parseMarkup(raw).some((segment) => segment.kind !== 'speech');
}

/**
 * The text as it has to be written out in the typing exercise: stage
 * directions gone, blanks kept as they stand.
 *
 * Blanks stay because typing is reproducing the script, braces and all -
 * unlike speaking, where you say a real name instead. The note is replaced by
 * a space rather than removed, so the words either side do not run together.
 */
export function textToType(raw: string): string {
  return parseMarkup(raw)
    .map((segment) => (segment.kind === 'note' ? ' ' : segment.text))
    .join('')
    .replace(/[ \t]+/g, ' ')
    .replace(/ *\n */g, '\n')
    .trim();
}

/** The directions of a passage on their own, for showing them apart from the
 *  text when the text itself is hidden. */
export function notesOf(raw: string): string[] {
  return parseMarkup(raw)
    .filter((segment) => segment.kind === 'note')
    .map((segment) => segment.text.replace(/^#\s*/, '').replace(/\s*#$/, '').trim())
    .filter((text) => text.length > 0);
}
