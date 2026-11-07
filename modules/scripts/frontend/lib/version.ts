/**
 * Version numbers as they are actually written into a script's title.
 *
 *   Beispiel-Skript - V1.2 (beta)
 *   Entscheider-Script v1.7.5-alpha
 *   Gatekeeper Version 2
 *
 * The title is where the version already lives - it is what you see in Word
 * and what you change before saving the next round. So it is read from there
 * rather than asked for a second time, and the field in the dialog starts out
 * filled in.
 *
 * `1.0-beta` is the canonical form: dots for the steps, a dash for the
 * pre-release. `formatVersion` writes it back the way Word shows it.
 */

/** A number, optionally followed by a pre-release word in brackets or after
 *  a dash. Everything before it ("V", "Version", "v") is how it is announced. */
const PATTERN = /\bV(?:ersion)?\s*(\d+(?:\.\d+)*)\s*(?:[-(\s]\s*(alpha|beta|rc)\s*\)?)?/i;

export type PreRelease = 'alpha' | 'beta' | 'rc';

export function detectVersion(title: string): string | undefined {
  const match = PATTERN.exec(title ?? '');
  if (!match) return undefined;
  const pre = match[2]?.toLowerCase();
  return pre ? `${match[1]}-${pre}` : match[1];
}

/**
 * The title without its version, so the two can be edited apart and put back
 * together on export. The separator in front of the version goes with it -
 * "Beispiel-Skript - V1.2 (beta)" is called "Beispiel-Skript", not "Beispiel-Skript -".
 */
export function stripVersion(title: string): string {
  const text = title ?? '';
  const match = PATTERN.exec(text);
  if (!match) return text.trim();

  const before = text.slice(0, match.index).replace(/[\s\-–—,·:]+$/, '');
  const after = text.slice(match.index + match[0].length).replace(/^[\s\-–—,·:]+/, '');
  return `${before} ${after}`.replace(/\s+/g, ' ').trim();
}

/** `1.2-beta` → `V1.2 (beta)` - the shape the Word templates use. */
export function formatVersion(version: string | null | undefined): string {
  const parsed = parse(version ?? '');
  if (parsed.nums.length === 0) return '';
  const number = parsed.nums.join('.');
  return parsed.pre ? `V${number} (${parsed.pre})` : `V${number}`;
}

/** A title with its version appended, for an export file's heading. */
export function titleWithVersion(title: string, version: string | null | undefined): string {
  const formatted = formatVersion(version);
  const base = stripVersion(title);
  return formatted ? `${base} - ${formatted}` : base;
}

interface Parsed {
  nums: number[];
  pre: PreRelease | null;
}

function parse(version: string): Parsed {
  const match = /^\s*v?(\d+(?:\.\d+)*)(?:[-\s(]+(alpha|beta|rc)\)?)?\s*$/i.exec(version);
  if (!match) {
    // Anything else still has to sort somewhere; an unreadable version is the
    // lowest one rather than a crash in the middle of a list.
    return { nums: [], pre: null };
  }
  return {
    nums: match[1].split('.').map((part) => Number(part)),
    pre: (match[2]?.toLowerCase() as PreRelease | undefined) ?? null
  };
}

/** A finished version outranks its own pre-releases; `alpha < beta < rc`. */
const PRE_RANK: Record<string, number> = { alpha: 0, beta: 1, rc: 2 };
const RELEASED = 3;

/** Negative when `a` is the older version - the comparator `Array.sort` wants. */
export function compareVersions(a: string, b: string): number {
  const left = parse(a);
  const right = parse(b);

  const length = Math.max(left.nums.length, right.nums.length);
  for (let i = 0; i < length; i++) {
    const diff = (left.nums[i] ?? 0) - (right.nums[i] ?? 0);
    if (diff !== 0) return diff;
  }

  return (left.pre ? PRE_RANK[left.pre] : RELEASED) - (right.pre ? PRE_RANK[right.pre] : RELEASED);
}

/**
 * The next version to suggest: one step up from the highest there is.
 *
 * A pre-release becomes its own release (`1.2-beta` → `1.2`), because that is
 * the usual next move; anything else raises the last number.
 */
export function nextVersion(existing: string[]): string {
  if (existing.length === 0) return '1.0';

  const highest = [...existing].sort(compareVersions).pop()!;
  const parsed = parse(highest);
  if (parsed.nums.length === 0) return '1.0';
  if (parsed.pre) return parsed.nums.join('.');

  const nums = [...parsed.nums];
  nums[nums.length - 1] += 1;
  return nums.join('.');
}

/** Safe for a file name: `1.7.5-alpha` keeps its dots, nothing else gets in. */
export function versionSlug(version: string | null | undefined): string {
  return (version ?? '').trim().replace(/[^\w.\-]+/g, '-').replace(/^-+|-+$/g, '');
}
