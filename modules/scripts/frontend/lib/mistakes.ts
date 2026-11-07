import { db } from '#core/api/db.ts';
import type { PracticeAttempt } from '#modules/scripts/frontend/types.ts';
import { diffWords, getWords, type WordDiffType } from './errorDetection';
import { textToType } from './scriptMarkup';

/**
 * Which words keep going wrong.
 *
 * Every attempt has always been stored with the text that was written, and
 * none of it was ever read back. One run tells you nothing - everyone
 * mistypes - but the same word failing across five runs is not a typo, it is
 * the passage fighting back, and it is the one thing worth drilling on its
 * own.
 */

export interface Stumble {
  /** Position in the passage, so the word can be found in its sentence. */
  index: number;
  word: string;
  count: number;
  /** How it went wrong, most recent last. */
  types: WordDiffType[];
}

/** Below this a word is noise, not a habit. */
const MIN_COUNT = 2;

/**
 * Attempts are capped: the interesting question is what goes wrong now, not
 * what went wrong when the passage was new and everything did.
 */
const MAX_ATTEMPTS = 20;

export async function loadAttempts(
  userId: string,
  sectionId: string
): Promise<PracticeAttempt[]> {
  const { data, error } = await db
    .from('practice_attempts')
    .select('*')
    .eq('user_id', userId)
    .eq('section_id', sectionId)
    .order('completed_at', { ascending: false });

  if (error) {
    console.error('[mistakes] loading attempts failed:', error);
    return [];
  }
  return (data ?? []).slice(0, MAX_ATTEMPTS) as PracticeAttempt[];
}

/**
 * Counts the failures per position of the passage.
 *
 * The same alignment the exercise itself uses, so a forgotten word is one
 * stumble at one position rather than a cascade across everything after it.
 */
export function countStumbles(sectionText: string, attempts: PracticeAttempt[]): Stumble[] {
  const expected = textToType(sectionText);
  const words = getWords(expected);
  if (words.length === 0) return [];

  const counts = new Map<number, Stumble>();

  for (const attempt of [...attempts].reverse()) {
    if (!attempt.typed_text?.trim()) continue;

    for (const entry of diffWords(expected, attempt.typed_text)) {
      // An extra word belongs to no position in the passage, so it cannot be
      // pinned to one. Those show up in the filler rule instead.
      if (entry.type === 'equal' || entry.expectedIndex === null) continue;

      const existing = counts.get(entry.expectedIndex);
      if (existing) {
        existing.count++;
        existing.types.push(entry.type);
      } else {
        counts.set(entry.expectedIndex, {
          index: entry.expectedIndex,
          word: entry.expected,
          count: 1,
          types: [entry.type]
        });
      }
    }
  }

  return [...counts.values()]
    .filter((stumble) => stumble.count >= MIN_COUNT)
    .sort((a, b) => b.count - a.count || a.index - b.index);
}

/**
 * The stumbles of a whole script in one request. One query per passage would
 * turn opening the overview into a dozen round trips.
 */
export async function loadStumblesForSections(
  userId: string,
  sections: { id: string; section_text: string }[]
): Promise<Map<string, Stumble[]>> {
  const result = new Map<string, Stumble[]>();
  if (sections.length === 0) return result;

  const { data, error } = await db
    .from('practice_attempts')
    .select('*')
    .eq('user_id', userId)
    .order('completed_at', { ascending: false });

  if (error) {
    console.error('[mistakes] loading attempts failed:', error);
    return result;
  }

  const bySection = new Map<string, PracticeAttempt[]>();
  for (const row of (data ?? []) as PracticeAttempt[]) {
    const list = bySection.get(row.section_id) ?? [];
    if (list.length < MAX_ATTEMPTS) list.push(row);
    bySection.set(row.section_id, list);
  }

  for (const section of sections) {
    const stumbles = countStumbles(section.section_text, bySection.get(section.id) ?? []);
    if (stumbles.length > 0) result.set(section.id, stumbles);
  }

  return result;
}

export async function loadStumbles(
  userId: string,
  sectionId: string,
  sectionText: string
): Promise<Stumble[]> {
  return countStumbles(sectionText, await loadAttempts(userId, sectionId));
}

/**
 * The passage with only the repeated stumbles taken out.
 *
 * Practising the whole passage again to get at six words spends most of the
 * effort on what already works. This is the "read only the part that went
 * wrong" step of the method, aimed by the record rather than by memory.
 */
export function drillText(sectionText: string, stumbles: Stumble[]): string {
  const blanks = new Set(stumbles.map((stumble) => stumble.index));
  const expected = textToType(sectionText);

  let index = 0;
  return expected.replace(/[^\s]+/g, (token) => {
    const [word] = getWords(token);
    if (!word) return token;
    const blank = blanks.has(index++);
    return blank ? '_'.repeat(Math.max(3, token.length)) : token;
  });
}
