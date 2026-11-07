import { describe, it, expect } from 'vitest';
import {
  spokenSeconds,
  sizeHint,
  formatSeconds,
  splitPoints,
  WORDS_PER_MINUTE,
  GOOD_SECONDS
} from './chunkSize';

const words = (n: number) => Array.from({ length: n }, (_, i) => `wort${i}`).join(' ');

describe('spokenSeconds', () => {
  it('measures at speaking pace, not reading pace', () => {
    expect(spokenSeconds(words(WORDS_PER_MINUTE))).toBeCloseTo(60, 5);
  });

  it('does not count stage directions - they are read, not said', () => {
    const withNote = `${words(30)}\n# Pause machen und auf die Antwort warten #`;
    expect(spokenSeconds(withNote)).toBeCloseTo(spokenSeconds(words(30)), 5);
  });

  it('is zero for an empty passage', () => {
    expect(spokenSeconds('')).toBe(0);
    expect(spokenSeconds('# nur eine Anweisung #')).toBe(0);
  });
});

describe('sizeHint', () => {
  it('flags a passage that is over the corridor', () => {
    expect(sizeHint(words(10))).toBe('short');
    expect(sizeHint(words(30))).toBe('good');
    expect(sizeHint(words(120))).toBe('long');
  });

  it('agrees with the corridor it is derived from', () => {
    const atLower = words(Math.ceil((GOOD_SECONDS.min / 60) * WORDS_PER_MINUTE));
    const atUpper = words(Math.floor((GOOD_SECONDS.max / 60) * WORDS_PER_MINUTE));
    expect(sizeHint(atLower)).toBe('good');
    expect(sizeHint(atUpper)).toBe('good');
  });
});

describe('formatSeconds', () => {
  it('reads as an estimate', () => {
    expect(formatSeconds(47.6)).toBe('~48 s');
    expect(formatSeconds(120)).toBe('~2 min');
    expect(formatSeconds(95)).toBe('~1:35 min');
  });
});

describe('splitPoints', () => {
  it('offers a cut after each sentence but the last', () => {
    const text = 'Erster Satz. Zweiter Satz. Dritter Satz.';
    const points = splitPoints(text);

    expect(points).toHaveLength(2);
    expect(text.slice(0, points[0])).toBe('Erster Satz.');
    expect(text.slice(0, points[1])).toBe('Erster Satz. Zweiter Satz.');
  });

  it('offers nothing when there is only one sentence', () => {
    expect(splitPoints('Nur ein Satz.')).toEqual([]);
    expect(splitPoints('')).toEqual([]);
  });
});
