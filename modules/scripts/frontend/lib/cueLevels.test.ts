import { describe, it, expect } from 'vitest';
import {
  cueText,
  splitSentences,
  maxCueLevelFor,
  clampCueLevel,
  advanceCueLevel,
  easeCueLevel,
  showsGoal,
  showsWords
} from './cueLevels';

const PASSAGE =
  'Kennst du das? Deine Kunden kommen über Empfehlungen. # kurz warten # Und selbst wenn jemand aufmerksam wird, schaut er auf deine Webseite.';

describe('maxCueLevelFor', () => {
  it('spreads the five levels over the score', () => {
    expect(maxCueLevelFor(0)).toBe(1);
    expect(maxCueLevelFor(2.5)).toBe(1);
    expect(maxCueLevelFor(3)).toBe(2);
    expect(maxCueLevelFor(6)).toBe(3);
    expect(maxCueLevelFor(9)).toBe(4);
    expect(maxCueLevelFor(12)).toBe(5);
    expect(maxCueLevelFor(15)).toBe(5);
  });

  it('stays inside the ladder for nonsense input', () => {
    expect(maxCueLevelFor(-4)).toBe(1);
    expect(maxCueLevelFor(999)).toBe(5);
  });
});

describe('clampCueLevel', () => {
  it('never lets the stored level run ahead of the score', () => {
    expect(clampCueLevel(5, 1)).toBe(1);
    expect(clampCueLevel(5, 15)).toBe(5);
  });

  it('keeps a stored level that sits below what the score allows', () => {
    expect(clampCueLevel(2, 15)).toBe(2);
  });

  it('treats a missing level as the lowest', () => {
    expect(clampCueLevel(undefined, 15)).toBe(1);
  });
});

describe('advanceCueLevel / easeCueLevel', () => {
  it('moves one step at a time and stops at the top', () => {
    expect(advanceCueLevel(1, 15)).toBe(2);
    expect(advanceCueLevel(5, 15)).toBe(5);
  });

  it('cannot advance past what the score allows', () => {
    expect(advanceCueLevel(1, 2)).toBe(1);
  });

  it('gives a cue back after a slip, down to the full text', () => {
    expect(easeCueLevel(4)).toBe(3);
    expect(easeCueLevel(1)).toBe(1);
  });
});

describe('cueText', () => {
  it('shows the whole text at level 1, without the stage direction', () => {
    const text = cueText(PASSAGE, 1);
    expect(text).toContain('Kennst du das?');
    expect(text).toContain('Webseite.');
    expect(text).not.toContain('kurz warten');
  });

  it('reduces every word to its first letter at level 2, keeping punctuation', () => {
    const lines = cueText('Kennst du das?', 2);
    expect(lines).toBe('K_____ d_ d__?');
  });

  it('keeps a blank intact, because a real name is said there', () => {
    expect(cueText('Hallo {Vorname}, hier ist Dustin.', 2)).toContain('{Vorname}');
  });

  it('gives only the opening words per sentence at level 3', () => {
    const lines = cueText(PASSAGE, 3).split('\n');
    expect(lines[1]).toBe('Deine Kunden kommen …');
    expect(lines[2]).toBe('Und selbst wenn …');
  });

  it('does not hand over a short sentence whole at level 3', () => {
    // "Kennst du das?" is three words - spelling it out would be more help
    // than level 2 gives, so it stays a skeleton.
    expect(cueText(PASSAGE, 3).split('\n')[0]).toBe('K_____ d_ d__?');
  });

  it('shows nothing from level 4 on', () => {
    expect(cueText(PASSAGE, 4)).toBe('');
    expect(cueText(PASSAGE, 5)).toBe('');
  });

  it('reveals something about fewer and fewer words as the level rises', () => {
    // Character count is no measure here - a skeleton is exactly as long as
    // the text. What shrinks is how many words the learner is given a hold on.
    const held = (level: 1 | 2 | 3) =>
      cueText(PASSAGE, level)
        .split(/\s+/)
        .filter((token) => /\p{L}/u.test(token.replace(/_/g, ''))).length;

    expect(held(3)).toBeLessThan(held(2));
    expect(held(2)).toBeLessThanOrEqual(held(1));
  });

  it('copes with an empty passage', () => {
    expect(cueText('', 2)).toBe('');
    expect(cueText('# nur eine Regieanweisung #', 2)).toBe('');
  });
});

describe('splitSentences', () => {
  it('splits on punctuation and on line breaks', () => {
    expect(splitSentences('Eins. Zwei!\nDrei ohne Punkt')).toEqual([
      'Eins.',
      'Zwei!',
      'Drei ohne Punkt'
    ]);
  });
});

describe('showsGoal / showsWords', () => {
  it('hands over from words to the goal between level 3 and 4', () => {
    const levels = [1, 2, 3, 4, 5] as const;
    expect(levels.filter(showsWords)).toEqual([1, 2, 3]);
    expect(showsGoal(4)).toBe(true);
    expect(showsGoal(3)).toBe(false);
  });
});
