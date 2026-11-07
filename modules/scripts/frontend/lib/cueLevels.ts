import type { LearningMode } from '#modules/scripts/frontend/types.ts';
import { textToType } from './scriptMarkup';
import { MAX_SCORE } from './progressLevels';

/**
 * How much of a passage is still on screen while it is being recalled.
 *
 * The support falls away step by step rather than in one jump, so that every
 * attempt is still an attempt at recall and not either copying or guessing:
 *
 *   1  the whole text - read once, then covered
 *   2  every word as its first letter: "W___ g___ e_ I____?"
 *   3  the opening words of each sentence, nothing else
 *   4  only what the passage is for
 *   5  nothing
 *
 * Level 2 sits above 3 on purpose. A skeleton of first letters still demands
 * every word, but it shows where each one goes; opening words give a way in
 * per sentence and leave the rest open, which is the harder of the two.
 *
 * The level is stored, not computed from the score, for two reasons: it may
 * only rise once a passage has come out clean twice in a row, and it falls
 * back after a slip. A score alone cannot express either.
 */

export const MIN_CUE_LEVEL: LearningMode = 1;
export const MAX_CUE_LEVEL: LearningMode = 5;

/** How many opening words level 3 keeps per sentence. */
const OPENING_WORDS = 3;

function asLevel(value: number): LearningMode {
  return Math.max(MIN_CUE_LEVEL, Math.min(MAX_CUE_LEVEL, Math.round(value))) as LearningMode;
}

/**
 * The highest level the score justifies. The stored level may sit below it -
 * after a slip, or before the criterion has been met - but never above, so a
 * passage that is barely known cannot end up blind.
 */
export function maxCueLevelFor(score: number): LearningMode {
  const clamped = Math.max(0, Math.min(score, MAX_SCORE));
  return asLevel(1 + Math.floor(clamped / 3));
}

export function clampCueLevel(stored: number | undefined, score: number): LearningMode {
  return asLevel(Math.min(stored ?? MIN_CUE_LEVEL, maxCueLevelFor(score)));
}

/** One step less support - only ever called once the criterion is met. */
export function advanceCueLevel(stored: number | undefined, score: number): LearningMode {
  return clampCueLevel(clampCueLevel(stored, score) + 1, score);
}

/** One step more support, after a mistake. Failing with too little on screen
 *  teaches nothing; the cue comes back and is taken away again. */
export function easeCueLevel(stored: number | undefined): LearningMode {
  return asLevel((stored ?? MIN_CUE_LEVEL) - 1);
}

/** Whether the passage's goal is the cue at this level. */
export function showsGoal(level: LearningMode): boolean {
  return level >= 4;
}

/** Whether any of the words themselves are still shown. */
export function showsWords(level: LearningMode): boolean {
  return level <= 3;
}

export const CUE_LEVEL_LABELS: Record<LearningMode, string> = {
  1: 'scripts.cue.1',
  2: 'scripts.cue.2',
  3: 'scripts.cue.3',
  4: 'scripts.cue.4',
  5: 'scripts.cue.5'
};

/**
 * Sentences of a passage.
 *
 * A line break ends a sentence too - these scripts are written line by line,
 * and a line without a full stop is still a unit of its own.
 */
export function splitSentences(text: string): string[] {
  return text
    .split('\n')
    .flatMap((line) => line.split(/(?<=[.!?…])\s+/))
    .map((sentence) => sentence.trim())
    .filter((sentence) => sentence.length > 0);
}

const LETTER = /\p{L}|\p{N}/u;

/**
 * A word reduced to its first letter, keeping its length and its punctuation:
 * "Interesse?" becomes "I________?". The shape stays readable as a line, so
 * the skeleton shows how much is missing without saying what.
 */
export function maskWord(token: string): string {
  // A blank is said as a real name, so there is nothing to reduce.
  if (token.startsWith('{')) return token;

  const chars = [...token];
  const first = chars.findIndex((char) => LETTER.test(char));
  if (first === -1) return token;

  let last = first;
  for (let i = first; i < chars.length; i++) {
    if (LETTER.test(chars[i])) last = i;
  }

  const lead = chars.slice(0, first).join('');
  const tail = chars.slice(last + 1).join('');
  const body = chars[first] + '_'.repeat(last - first);
  return lead + body + tail;
}

function words(sentence: string): string[] {
  return sentence.split(/\s+/).filter((word) => word.length > 0);
}

/**
 * The passage as it is shown at this level. Stage directions are left out -
 * they are read, never recited, and the exercise shows them separately.
 */
export function cueText(raw: string, level: LearningMode): string {
  const spoken = textToType(raw);
  if (!spoken || !showsWords(level)) return '';
  if (level === 1) return spoken;

  const sentences = splitSentences(spoken);

  if (level === 2) {
    return sentences.map((sentence) => words(sentence).map(maskWord).join(' ')).join('\n');
  }

  return sentences
    .map((sentence) => {
      const all = words(sentence);
      // A sentence no longer than the opening would be handed over whole,
      // which is more than level 2 gives away, not less. It keeps its
      // skeleton instead.
      if (all.length <= OPENING_WORDS) return all.map(maskWord).join(' ');
      return `${all.slice(0, OPENING_WORDS).join(' ')} …`;
    })
    .join('\n');
}
