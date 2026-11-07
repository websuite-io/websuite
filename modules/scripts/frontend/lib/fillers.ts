import { getWords } from './errorDetection';

/**
 * The "ähm" that nobody hears themselves say.
 *
 * The read-along tracker already collects every recognised word that matched
 * nothing in the script, and throws it away - which is right for following
 * the position, but those leftovers are mostly filler. Counting them costs
 * nothing and answers a question the delivery report could not: not how fast
 * or how loud, but how much noise sits between the sentences.
 *
 * Kept deliberately short. A long list turns ordinary words into mistakes:
 * "genau" and "ja" are filler between two sentences and perfectly good words
 * inside one, and only the ones that matched nothing in the script get here.
 */
const FILLERS = new Set([
  'äh',
  'ähm',
  'ähhh',
  'öh',
  'öhm',
  'hm',
  'hmm',
  'mhm',
  'also',
  'halt',
  'genau',
  'quasi',
  'sozusagen',
  'eigentlich',
  'irgendwie',
  'praktisch',
  'ne',
  'nech',
  'gell',
  'okay',
  'ok'
]);

export function isFiller(word: string): boolean {
  const [normalized] = getWords(word);
  return normalized ? FILLERS.has(normalized) : false;
}

/** How many of the unmatched words were filler. */
export function countFillers(words: string[]): number {
  return words.filter(isFiller).length;
}

/** The unmatched words that were not filler - those are real slips. */
export function withoutFillers(words: string[]): string[] {
  return words.filter((word) => !isFiller(word));
}

/** The filler actually said, most frequent first, for naming them back. */
export function fillerBreakdown(words: string[]): { word: string; count: number }[] {
  const counts = new Map<string, number>();

  for (const word of words) {
    const [normalized] = getWords(word);
    if (!normalized || !FILLERS.has(normalized)) continue;
    counts.set(normalized, (counts.get(normalized) ?? 0) + 1);
  }

  return [...counts.entries()]
    .map(([word, count]) => ({ word, count }))
    .sort((a, b) => b.count - a.count);
}
