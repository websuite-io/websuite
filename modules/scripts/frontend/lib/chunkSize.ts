import { getWords } from './errorDetection';
import { textToType } from './scriptMarkup';
import { splitSentences } from './cueLevels';

/**
 * How long a passage takes to say, and whether that is a workable size.
 *
 * A passage should hold one thought - roughly one to three sentences, ten to
 * twenty-five seconds. Longer than that and it stops being one thing to
 * recall: the learner ends up practising the transitions inside it instead of
 * the passage itself, and every mistake anywhere costs the whole run.
 *
 * Nothing here forbids anything. Passage boundaries are the author's call,
 * and a long one is sometimes right; the estimate is shown so that it is at
 * least a decision.
 */

/**
 * The middle of the pace the app asks for elsewhere: `deliveryRules` rates
 * 95-140 words per minute as good, so a passage is measured at the speed it
 * is meant to be delivered, not at reading speed.
 */
export const WORDS_PER_MINUTE = 110;

export const GOOD_SECONDS = { min: 10, max: 25 } as const;

export type SizeHint = 'short' | 'good' | 'long';

/** Seconds the passage takes to say, stage directions not counted. */
export function spokenSeconds(raw: string): number {
  const count = getWords(textToType(raw)).length;
  return (count / WORDS_PER_MINUTE) * 60;
}

export function sizeHint(raw: string): SizeHint {
  const seconds = spokenSeconds(raw);
  if (seconds < GOOD_SECONDS.min) return 'short';
  if (seconds > GOOD_SECONDS.max) return 'long';
  return 'good';
}

/** "~48 s" - rounded, because the estimate is not worth a decimal. */
export function formatSeconds(seconds: number): string {
  if (seconds < 60) return `~${Math.round(seconds)} s`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds - minutes * 60);
  return rest === 0 ? `~${minutes} min` : `~${minutes}:${String(rest).padStart(2, '0')} min`;
}

export const SIZE_HINT_TEXT: Record<SizeHint, string> = {
  short: 'scripts.lib.size.short',
  good: 'scripts.lib.size.good',
  long: 'scripts.lib.size.long'
};

/**
 * Where a passage could sensibly be cut: after each sentence but the last.
 * Offered as a list of character offsets so the editor can put a button
 * exactly there instead of asking the author to find the spot.
 */
export function splitPoints(raw: string): number[] {
  const spoken = textToType(raw);
  const sentences = splitSentences(spoken);
  if (sentences.length < 2) return [];

  const points: number[] = [];
  let searchFrom = 0;

  for (const sentence of sentences.slice(0, -1)) {
    const index = spoken.indexOf(sentence, searchFrom);
    if (index === -1) continue;
    searchFrom = index + sentence.length;
    points.push(searchFrom);
  }

  return points;
}
