import { describe, it, expect } from 'vitest';
import { countStumbles, drillText, type Stumble } from './mistakes';
import type { PracticeAttempt } from '#modules/scripts/frontend/types.ts';

const SECTION = 'Deine Kunden kommen über Empfehlungen.';

const attempt = (text: string): PracticeAttempt => ({
  id: crypto.randomUUID(),
  user_id: 'u',
  section_id: 's',
  mode: 3,
  error_count: 0,
  completed_at: new Date().toISOString(),
  typed_text: text
});

describe('countStumbles', () => {
  it('ignores a word that went wrong only once', () => {
    const stumbles = countStumbles(SECTION, [
      attempt('Deine Kunden kommen über Kollegen.'),
      attempt('Deine Kunden kommen über Empfehlungen.')
    ]);
    expect(stumbles).toEqual([]);
  });

  it('reports a word that keeps going wrong', () => {
    const stumbles = countStumbles(SECTION, [
      attempt('Deine Kunden kommen über Kollegen.'),
      attempt('Deine Kunden kommen über Freunde.'),
      attempt('Deine Kunden kommen über Empfehlungen.')
    ]);

    expect(stumbles).toHaveLength(1);
    expect(stumbles[0].word).toBe('empfehlungen');
    expect(stumbles[0].count).toBe(2);
  });

  it('counts one forgotten word once, not everything after it', () => {
    const stumbles = countStumbles(SECTION, [
      attempt('Deine kommen über Empfehlungen.'),
      attempt('Deine kommen über Empfehlungen.')
    ]);

    expect(stumbles).toHaveLength(1);
    expect(stumbles[0].word).toBe('kunden');
    expect(stumbles[0].types).toEqual(['missing', 'missing']);
  });

  it('sorts the worst offender first', () => {
    const stumbles = countStumbles(SECTION, [
      attempt('Deine X kommen über Y.'),
      attempt('Deine Kunden kommen über Y.'),
      attempt('Deine Kunden kommen über Y.')
    ]);

    expect(stumbles.map((s) => s.word)).toEqual(['empfehlungen']);
  });

  it('copes with empty input', () => {
    expect(countStumbles(SECTION, [])).toEqual([]);
    expect(countStumbles('', [attempt('irgendwas')])).toEqual([]);
  });
});

describe('drillText', () => {
  it('blanks out only the repeated stumbles', () => {
    const stumbles: Stumble[] = [{ index: 4, word: 'empfehlungen', count: 3, types: ['wrong'] }];
    const drill = drillText(SECTION, stumbles);

    expect(drill).toContain('Deine Kunden kommen über');
    expect(drill).not.toContain('Empfehlungen');
    expect(drill).toMatch(/_{3,}/);
  });

  it('leaves the passage alone when nothing repeats', () => {
    expect(drillText(SECTION, [])).toBe(SECTION);
  });
});
