const INVISIBLE_CHARS = /\p{Cf}/gu;

/**
 * Entfernt unsichtbare Steuerzeichen (weiche Trennstriche, Zero-Width-Spaces,
 * Bidi-Marker wie U+202D) und vereinheitlicht Unicode-Kompositionen. Solche
 * Zeichen landen beim Einfuegen aus Word/PDF/Web im Skript-Text und fuehren
 * sonst zu Fehlern zwischen optisch identischen Woertern.
 */
export function sanitizeText(text: string): string {
  return text.replace(INVISIBLE_CHARS, '').normalize('NFC');
}

export function normalizeText(text: string): string {
  return sanitizeText(text)
    .toLowerCase()
    .replace(/[\s\p{P}]+/gu, ' ')
    .trim();
}

export function getWords(text: string): string[] {
  const normalized = normalizeText(text);
  return normalized ? normalized.split(' ').filter(w => w.length > 0) : [];
}

import { canonicalizeWord, expandGluedDigits } from './numberWords';

export type WordDiffType = 'equal' | 'wrong' | 'missing' | 'extra';

export interface WordDiffEntry {
  type: WordDiffType;
  /** '' for an extra word that has no counterpart in the original. */
  expected: string;
  /** '' for a word the user has not written. */
  actual: string;
  expectedIndex: number | null;
  actualIndex: number | null;
}

export interface WordError {
  index: number;
  expected: string;
  actual: string;
  type: 'wrong' | 'missing' | 'extra';
}

/**
 * Pairs up the leftover words of one mismatching stretch: a word that is
 * missing AND a word that is extra in the same place is a single substitution
 * ("wrong"), not two separate problems.
 */
function mergeSubstitutions(entries: WordDiffEntry[]): WordDiffEntry[] {
  const merged: WordDiffEntry[] = [];
  let i = 0;

  while (i < entries.length) {
    if (entries[i].type === 'equal') {
      merged.push(entries[i]);
      i++;
      continue;
    }

    let end = i;
    while (end < entries.length && entries[end].type !== 'equal') end++;

    const run = entries.slice(i, end);
    const missing = run.filter((e) => e.type === 'missing');
    const extra = run.filter((e) => e.type === 'extra');
    const pairs = Math.min(missing.length, extra.length);

    for (let p = 0; p < pairs; p++) {
      merged.push({
        type: 'wrong',
        expected: missing[p].expected,
        actual: extra[p].actual,
        expectedIndex: missing[p].expectedIndex,
        actualIndex: extra[p].actualIndex
      });
    }
    for (let p = pairs; p < missing.length; p++) merged.push(missing[p]);
    for (let p = pairs; p < extra.length; p++) merged.push(extra[p]);

    i = end;
  }

  return merged;
}

/**
 * Aligns what was typed against the original with a longest-common-subsequence
 * diff.
 *
 * The previous implementation compared word i against word i. A single
 * inserted or forgotten word shifted everything after it, so one mistake was
 * reported as a cascade of wrong words - each of them also costing score
 * points. An alignment reports one insertion as one extra word.
 */
export function diffWords(expected: string, actual: string): WordDiffEntry[] {
  const expectedWords = getWords(expected);
  // Numbers are compared by value, so a script that spells out "zwei" accepts
  // a dictated "2" - recognisers choose the notation, not the speaker.
  const actualWords = expandGluedDigits(getWords(actual), expectedWords);
  const expectedKeys = expectedWords.map(canonicalizeWord);
  const actualKeys = actualWords.map(canonicalizeWord);
  const n = expectedWords.length;
  const m = actualWords.length;

  // lcs[i][j] = length of the longest common subsequence of the suffixes
  // starting at i and j. Built backwards so the walk below can run forwards.
  const lcs: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      lcs[i][j] =
        expectedKeys[i] === actualKeys[j]
          ? lcs[i + 1][j + 1] + 1
          : Math.max(lcs[i + 1][j], lcs[i][j + 1]);
    }
  }

  const entries: WordDiffEntry[] = [];
  let i = 0;
  let j = 0;

  while (i < n && j < m) {
    if (expectedKeys[i] === actualKeys[j]) {
      entries.push({
        type: 'equal',
        expected: expectedWords[i],
        actual: actualWords[j],
        expectedIndex: i,
        actualIndex: j
      });
      i++;
      j++;
    } else if (lcs[i + 1][j] >= lcs[i][j + 1]) {
      entries.push({
        type: 'missing',
        expected: expectedWords[i],
        actual: '',
        expectedIndex: i,
        actualIndex: null
      });
      i++;
    } else {
      entries.push({
        type: 'extra',
        expected: '',
        actual: actualWords[j],
        expectedIndex: null,
        actualIndex: j
      });
      j++;
    }
  }

  while (i < n) {
    entries.push({
      type: 'missing',
      expected: expectedWords[i],
      actual: '',
      expectedIndex: i,
      actualIndex: null
    });
    i++;
  }
  while (j < m) {
    entries.push({
      type: 'extra',
      expected: '',
      actual: actualWords[j],
      expectedIndex: null,
      actualIndex: j
    });
    j++;
  }

  return mergeSubstitutions(entries);
}

/**
 * Drops the words the user simply has not reached yet. Used for live feedback
 * while typing, where everything after the cursor is trivially "missing".
 */
export function trimUnwritten(entries: WordDiffEntry[]): WordDiffEntry[] {
  let lastWritten = -1;
  for (let i = 0; i < entries.length; i++) {
    if (entries[i].actualIndex !== null) lastWritten = i;
  }
  return entries.slice(0, lastWritten + 1);
}

export function detectWordErrors(expected: string, actual: string): WordError[] {
  return diffWords(expected, actual)
    .filter((entry) => entry.type !== 'equal')
    .map((entry) => ({
      index: entry.expectedIndex ?? entry.actualIndex ?? 0,
      expected: entry.expected,
      actual: entry.actual,
      type: entry.type as WordError['type']
    }));
}

export interface ErrorPenalties {
  wrongWordPenalty: number;
  missingWordPenalty: number;
  extraWordPenalty: number;
  successReward: number;
}

export function calculateNewScoreWithPenalties(
  currentScore: number,
  wordErrors: WordError[],
  penalties: ErrorPenalties
): { newScore: number; scoreChange: number } {
  let scoreChange = 0;

  if (wordErrors.length === 0) {
    scoreChange = penalties.successReward;
  } else {
    const wrongCount = wordErrors.filter(e => e.type === 'wrong').length;
    const missingCount = wordErrors.filter(e => e.type === 'missing').length;
    const extraCount = wordErrors.filter(e => e.type === 'extra').length;

    scoreChange -= wrongCount * penalties.wrongWordPenalty;
    scoreChange -= missingCount * penalties.missingWordPenalty;
    scoreChange -= extraCount * penalties.extraWordPenalty;
  }

  const newScore = Math.max(0, Math.min(15, currentScore + scoreChange));
  const actualChange = newScore - currentScore;

  return {
    newScore,
    scoreChange: actualChange
  };
}

export function calculateNewScore(
  currentScore: number,
  errorCount: number
): { newScore: number; scoreChange: number } {
  let scoreChange = 0;

  if (errorCount === 0) {
    scoreChange = 1;
  } else {
    scoreChange = -0.5;
  }

  const newScore = Math.max(0, Math.min(15, currentScore + scoreChange));
  const actualChange = newScore - currentScore;

  return {
    newScore,
    scoreChange: actualChange
  };
}

export function getModeForScore(score: number): 1 | 2 | 3 {
  if (score < 5) {
    return 1;
  } else if (score < 11) {
    return 2;
  } else {
    return 3;
  }
}
