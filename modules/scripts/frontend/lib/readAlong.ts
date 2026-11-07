import { getWords, sanitizeText } from './errorDetection';
import { canonicalizeWord, splitDigits } from './numberWords';
import { parseMarkup, type SegmentKind } from './scriptMarkup';

export interface DisplayToken {
  /** The original spelling, including trailing punctuation. */
  text: string;
  /** The normalised form, identical to the matching entry in getWords(). */
  word: string;
  /** True when the token ends in a hyphen, so it should render without a gap. */
  joinNext: boolean;
}

/**
 * Splits text into display tokens that line up one-to-one with getWords().
 *
 * Both use the same character classes - a word is a run of characters that is
 * neither whitespace nor punctuation - so the highlighted words on screen can
 * never drift out of step with the words being matched.
 */
export function tokenizeForDisplay(text: string): DisplayToken[] {
  const matches = sanitizeText(text).match(/[\p{P}]*[^\s\p{P}]+[\p{P}]*/gu) ?? [];

  return matches
    .map((raw) => {
      const [word] = getWords(raw);
      return word ? { text: raw, word, joinNext: /-$/.test(raw) } : null;
    })
    .filter((token): token is DisplayToken => token !== null);
}

export interface ScriptToken extends DisplayToken {
  kind: SegmentKind;
  /**
   * Where this token sits in the list of words that are actually checked.
   * -1 for a stage direction and for a blank: neither is spoken as written,
   * so neither may take up a place in the comparison.
   */
  wordIndex: number;
}

/**
 * Tokenises a passage for the teleprompter, keeping directions and blanks as
 * whole tokens of their own.
 *
 * A direction is one token rather than a run of words because it is read at a
 * glance, not recited - and a blank is one token because what fills it is a
 * name nobody can predict. Both therefore carry `wordIndex: -1`, and the
 * words that are checked keep an unbroken numbering around them.
 */
export function tokenizeScript(text: string): ScriptToken[] {
  const tokens: ScriptToken[] = [];
  let wordIndex = 0;

  for (const segment of parseMarkup(text)) {
    if (segment.kind === 'speech') {
      for (const token of tokenizeForDisplay(segment.text)) {
        tokens.push({ ...token, kind: 'speech', wordIndex: wordIndex++ });
      }
      continue;
    }

    // Strip the markers themselves - they are notation, not content.
    const inner =
      segment.kind === 'note'
        ? segment.text.replace(/^#\s*/, '').replace(/\s*#$/, '').trim()
        : segment.text.replace(/^\{/, '').replace(/\}$/, '').trim();

    if (!inner) continue;
    tokens.push({ text: inner, word: '', joinNext: false, kind: segment.kind, wordIndex: -1 });
  }

  return tokens;
}

/** The words a run is measured against - everything except directions and
 *  blanks, in order, lined up with each token's `wordIndex`. */
export function checkedWords(tokens: ScriptToken[]): string[] {
  return tokens.filter((token) => token.wordIndex >= 0).map((token) => token.word);
}

export type WordStatus = 'pending' | 'correct' | 'approximate' | 'skipped';

export interface ReadAlongState {
  /** One entry per expected word, in order. */
  statuses: WordStatus[];
  /** Index of the next word we expect to hear. */
  cursor: number;
  /** Words that were recognised but matched nothing - kept for diagnostics. */
  ignored: string[];
}

export interface ReadAlongOptions {
  /** How far ahead a spoken word may match, to tolerate skipped words. */
  lookahead: number;
  /** Minimum similarity (0..1) for a non-identical word to still count. */
  threshold: number;
  /**
   * Below this length a word must match exactly. On short words the
   * similarity ratio is far too coarse - "ist" scores 0.75 against "bist",
   * which would wrongly advance the cursor past a word that was never said.
   */
  minFuzzyLength: number;
}

export const DEFAULT_OPTIONS: ReadAlongOptions = {
  lookahead: 4,
  threshold: 0.7,
  minFuzzyLength: 5
};

/**
 * The same tracker, unforgiving, for when a run is being marked.
 *
 * Following along and being examined are different jobs. Following along
 * should survive a bad recogniser, so it looks four words ahead and accepts a
 * rough match; that same leniency lets a skipped word pass unnoticed, which
 * is fine for a teleprompter and useless for a score. With a lookahead of one
 * nothing can be quietly stepped over.
 */
export const STRICT_OPTIONS: ReadAlongOptions = {
  lookahead: 1,
  threshold: 0.85,
  minFuzzyLength: 6
};

/**
 * @param startIndex Begin partway through the script. Everything before it
 *   counts as already spoken, so progress and the check stay consistent when
 *   the reader deliberately starts in the middle.
 */
export function createState(expectedWords: string[], startIndex = 0): ReadAlongState {
  const cursor = Math.max(0, Math.min(startIndex, expectedWords.length));
  const statuses = new Array<WordStatus>(expectedWords.length).fill('pending');
  for (let i = 0; i < cursor; i++) statuses[i] = 'correct';

  return { statuses, cursor, ignored: [] };
}

/**
 * Grows the state when more words become available - a branching script only
 * learns the next passage once a branch has been chosen. Rebuilding the state
 * instead would throw away everything already spoken.
 */
export function extendState(state: ReadAlongState, length: number): ReadAlongState {
  if (length <= state.statuses.length) return state;

  const statuses = [...state.statuses];
  while (statuses.length < length) statuses.push('pending');
  return { ...state, statuses };
}

/** Classic Levenshtein distance over two short strings. */
export function levenshtein(a: string, b: string): number {
  if (a === b) return 0;
  if (!a.length) return b.length;
  if (!b.length) return a.length;

  let previous = Array.from({ length: b.length + 1 }, (_, i) => i);

  for (let i = 1; i <= a.length; i++) {
    const current = [i];
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      current[j] = Math.min(
        current[j - 1] + 1,
        previous[j] + 1,
        previous[j - 1] + cost
      );
    }
    previous = current;
  }

  return previous[b.length];
}

/** 1 for identical words, 0 for nothing in common. */
export function similarity(a: string, b: string): number {
  const longest = Math.max(a.length, b.length);
  if (longest === 0) return 1;
  return 1 - levenshtein(a, b) / longest;
}

/**
 * Advances the cursor by one recognised word.
 *
 * Speech recognition is never perfect, and a small local model even less so.
 * Rather than demanding a correct transcript, this only asks "is this roughly
 * one of the next few words I expect?" - the script is known, so following the
 * position is a much easier problem than transcribing. Anything that matches
 * nothing is ignored instead of reported, so filler words and recognition
 * noise do not turn into false errors.
 */
export function consumeWord(
  expectedWords: string[],
  state: ReadAlongState,
  spokenWord: string,
  options: ReadAlongOptions = DEFAULT_OPTIONS
): ReadAlongState {
  const word = spokenWord.trim();
  if (!word || state.cursor >= expectedWords.length) return state;

  const limit = Math.min(state.cursor + options.lookahead, expectedWords.length);
  const spokenCanonical = canonicalizeWord(word);

  let matchIndex = -1;
  let matchExact = false;

  for (let i = state.cursor; i < limit; i++) {
    // Compared through the canonical form, so a script that spells out "zwei"
    // still matches a recogniser that wrote "2", and the other way round.
    if (canonicalizeWord(expectedWords[i]) === spokenCanonical) {
      matchIndex = i;
      matchExact = true;
      break;
    }
  }

  if (matchIndex === -1) {
    // No exact hit - take the closest word above the threshold, earliest wins
    // so a common word later in the window cannot pull the cursor forward.
    let best = 0;
    for (let i = state.cursor; i < limit; i++) {
      const candidate = expectedWords[i];
      if (Math.max(candidate.length, word.length) < options.minFuzzyLength) continue;

      const score = similarity(candidate, word);
      if (score >= options.threshold && score > best) {
        best = score;
        matchIndex = i;
      }
    }
  }

  if (matchIndex === -1) {
    // "zwei drei" is usually recognised as "23" - one token with no separator,
    // which can never line up with two script words. If the number as a whole
    // fits nowhere, try its digits one after another.
    const digits = splitDigits(word);
    if (digits) {
      let next = state;
      let advanced = false;
      for (const digit of digits) {
        const after = consumeWord(expectedWords, next, digit, options);
        if (after.cursor > next.cursor) advanced = true;
        next = after;
      }
      if (advanced) return next;
    }

    return { ...state, ignored: [...state.ignored, word] };
  }

  const statuses = [...state.statuses];
  for (let i = state.cursor; i < matchIndex; i++) {
    statuses[i] = 'skipped';
  }
  statuses[matchIndex] = matchExact ? 'correct' : 'approximate';

  return { statuses, cursor: matchIndex + 1, ignored: state.ignored };
}

export function consumeText(
  expectedWords: string[],
  state: ReadAlongState,
  text: string,
  options: ReadAlongOptions = DEFAULT_OPTIONS
): ReadAlongState {
  let next = state;
  for (const word of getWords(text)) {
    next = consumeWord(expectedWords, next, word, options);
  }
  return next;
}

export interface ReadAlongProgress {
  total: number;
  spoken: number;
  correct: number;
  approximate: number;
  skipped: number;
  /** 0..1 over the whole section. */
  ratio: number;
}

export function summarize(state: ReadAlongState): ReadAlongProgress {
  const total = state.statuses.length;
  let correct = 0;
  let approximate = 0;
  let skipped = 0;

  for (const status of state.statuses) {
    if (status === 'correct') correct++;
    else if (status === 'approximate') approximate++;
    else if (status === 'skipped') skipped++;
  }

  return {
    total,
    spoken: correct + approximate + skipped,
    correct,
    approximate,
    skipped,
    ratio: total === 0 ? 0 : state.cursor / total
  };
}
