import { sanitizeText } from './errorDetection';

/**
 * Reads a script as it is actually written down - a numbered outline with
 * indented answers underneath - and turns it into passages and branches.
 *
 *   1. Einstieg
 *   # Dritte Person hebt ab und begrüßt dich
 *   Hallo, hier ist Max Mustermann von der Beispiel GmbH.
 *
 *     ● Erfolg: Du wirst direkt durchgestellt:
 *         Übergang zum Entscheider-Skript!
 *     ● Rückfrage: Gerade nicht erreichbar / keine Zeit:
 *         "Wann soll ich wieder anrufen…"
 *         # Antwort
 *
 * Three signals carry the whole structure:
 *   - a numbered short line starts a new passage and names it,
 *   - a bullet is an answer, and what is indented under it is where that
 *     answer leads,
 *   - indentation says what belongs to what.
 *
 * `#` is deliberately NOT a heading here, unlike in Markdown: in these
 * scripts it already means a stage direction, and that meaning wins.
 */

export interface ImportedSection {
  /** What the passage is for, if the source says. Becomes the recall cue
   *  once the words themselves are hidden. */
  goal?: string;
  /** A temporary handle used only until the rows are written. */
  key: string;
  title: string;
  text: string;
  /** Bedeutung beim Anruf (0.11) - nur aus JSON; Word und Text kennen keine. */
  outcome?: string;
}

export interface ImportedBranch {
  from: string;
  to: string;
  label: string;
  /** Bedeutung beim Anruf (0.11) - nur aus JSON. */
  outcome?: string;
}

export interface ImportedScript {
  title: string;
  sections: ImportedSection[];
  branches: ImportedBranch[];
}

const BULLET = /^([ \t]*)[-*•●○▪>→][ \t]+(.*)$/;
/** "1. Einstieg", "2.3 Bedarf (X)", "4) Abschluss" - a number and a short name. */
const HEADING = /^([ \t]*)(\d+(?:\.\d+)*)[.)]?[ \t]+(\S.*)$/;

/**
 * A line read as a numbered heading, or null when it is not one.
 *
 * Exported because the Word import has to recognise the very same headings -
 * and, more importantly, has to name them the same way, or the goals it reads
 * alongside them would be filed under a title no passage ever gets.
 */
export function parseHeadingLine(line: string): { number: string; name: string } | null {
  const match = HEADING.exec(line);
  if (!match || !looksLikeHeading(match[3])) return null;
  return { number: match[2], name: match[3].trim() };
}

/** The canonical name of a numbered heading, as `parseRawScript` writes it. */
export function headingTitle(line: string): string | null {
  const heading = parseHeadingLine(line);
  return heading ? `${heading.number}. ${heading.name}` : null;
}

/** Tabs count as four columns, so mixed indentation still nests correctly. */
function indentOf(prefix: string): number {
  let width = 0;
  for (const char of prefix) width += char === '\t' ? 4 : 1;
  return width;
}

export function looksLikeHeading(name: string): boolean {
  const trimmed = name.trim();
  // A heading names something; a sentence says something. Length and final
  // punctuation tell them apart reliably enough, and the preview shows the
  // outcome before anything is written.
  if (trimmed.length === 0 || trimmed.length > 60) return false;
  if (/[.!?"„”]$/.test(trimmed)) return false;
  if (trimmed.includes('#') || trimmed.includes('{')) return false;
  return true;
}

/** The part of a bullet that names the answer: everything before a trailing
 *  colon, which is how these outlines mark "and then this happens". */
export function splitBullet(content: string): { label: string; rest: string } {
  const trimmed = content.trim();
  if (trimmed.endsWith(':')) return { label: trimmed.slice(0, -1).trim(), rest: '' };

  const colon = trimmed.indexOf(':');
  if (colon > 0 && colon <= 60) {
    return { label: trimmed.slice(0, colon).trim(), rest: trimmed.slice(colon + 1).trim() };
  }
  return { label: trimmed.length > 60 ? `${trimmed.slice(0, 60)}…` : trimmed, rest: '' };
}

export function parseRawScript(raw: string): ImportedScript {
  const lines = sanitizeText(raw).replace(/\r\n?/g, '\n').split('\n');

  const sections: ImportedSection[] = [];
  const branches: ImportedBranch[] = [];
  let counter = 0;

  const addSection = (title: string): ImportedSection => {
    const section: ImportedSection = { key: `s${++counter}`, title, text: '' };
    sections.push(section);
    return section;
  };

  // The innermost passage is at the end. A line pops everything indented as
  // far as itself or further, then belongs to what is left on top.
  let stack: { indent: number; section: ImportedSection }[] = [];
  const current = () => stack[stack.length - 1]?.section;

  /** The script's own name: anything written above the first heading. */
  const preamble: string[] = [];

  for (const line of lines) {
    if (!line.trim()) {
      if (current()) current()!.text += '\n';
      else preamble.push('');
      continue;
    }

    const heading = HEADING.exec(line);
    if (heading && looksLikeHeading(heading[3])) {
      const section = addSection(`${heading[2]}. ${heading[3].trim()}`);
      stack = [{ indent: indentOf(heading[1]), section }];
      continue;
    }

    const bullet = BULLET.exec(line);
    if (bullet && stack.length > 0) {
      const indent = indentOf(bullet[1]);
      while (stack.length > 1 && stack[stack.length - 1].indent >= indent) stack.pop();

      const parent = current()!;
      const { label, rest } = splitBullet(bullet[2]);
      const section = addSection(label);
      section.text = rest;
      branches.push({ from: parent.key, to: section.key, label });
      stack.push({ indent, section });
      continue;
    }

    const indent = indentOf(/^[ \t]*/.exec(line)![0]);
    while (stack.length > 1 && indent <= stack[stack.length - 1].indent) stack.pop();

    if (!current()) {
      preamble.push(line.trim());
      continue;
    }
    current()!.text += `${line.trim()}\n`;
  }

  // Nothing structural at all: the whole thing is one script, split on blank
  // lines the way the paste field has always done it.
  if (sections.length === 0) {
    const blocks = sanitizeText(raw)
      .split(/\n\s*\n/)
      .map((block) => block.trim())
      .filter(Boolean);
    return {
      title: '',
      sections: blocks.map((text, index) => ({ key: `s${index + 1}`, title: '', text })),
      branches: []
    };
  }

  for (const section of sections) section.text = section.text.trim();

  return {
    title: preamble.filter(Boolean).join(' ').slice(0, 80),
    sections,
    branches
  };
}

/** Accepts the same structure as JSON, for anything a generator produces. */
export function parseScriptJson(raw: string): ImportedScript | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return null;
  }

  if (!parsed || typeof parsed !== 'object') return null;
  const value = parsed as Record<string, unknown>;
  if (!Array.isArray(value.sections)) return null;

  const sections: ImportedSection[] = [];
  for (const [index, entry] of value.sections.entries()) {
    if (!entry || typeof entry !== 'object') continue;
    const row = entry as Record<string, unknown>;
    sections.push({
      key: typeof row.key === 'string' && row.key ? row.key : `s${index + 1}`,
      title: typeof row.title === 'string' ? row.title : '',
      goal: typeof row.goal === 'string' ? row.goal : undefined,
      text: typeof row.text === 'string' ? row.text : '',
      ...(typeof row.outcome === 'string' && row.outcome ? { outcome: row.outcome.slice(0, 40) } : {})
    });
  }
  if (sections.length === 0) return null;

  const known = new Set(sections.map((section) => section.key));
  const branches: ImportedBranch[] = [];
  for (const entry of Array.isArray(value.branches) ? value.branches : []) {
    if (!entry || typeof entry !== 'object') continue;
    const row = entry as Record<string, unknown>;
    if (typeof row.from !== 'string' || typeof row.to !== 'string') continue;
    // A branch to a passage that is not in the file would become an edge
    // pointing nowhere, which the canvas cannot draw.
    if (!known.has(row.from) || !known.has(row.to)) continue;
    branches.push({
      from: row.from,
      to: row.to,
      label: typeof row.label === 'string' ? row.label : 'weiter',
      ...(typeof row.outcome === 'string' && row.outcome ? { outcome: row.outcome.slice(0, 40) } : {})
    });
  }

  return {
    title: typeof value.title === 'string' ? value.title : '',
    sections,
    branches
  };
}

/** Whichever of the two the text turns out to be. */
export function parseImport(raw: string): ImportedScript {
  return parseScriptJson(raw) ?? parseRawScript(raw);
}
