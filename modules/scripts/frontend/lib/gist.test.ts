import { describe, it, expect } from 'vitest';
import { suggestKeyWords, gradeGist, gistPassed, isStopword } from './gist';

const PASSAGE =
  'Deine bestehenden Kunden sind zufrieden, aber neue Kunden kommen über Empfehlungen.';

describe('isStopword', () => {
  it('knows the words that carry nothing', () => {
    expect(isStopword('aber')).toBe(true);
    expect(isStopword('Und')).toBe(true);
    expect(isStopword('Empfehlungen')).toBe(false);
  });
});

describe('suggestKeyWords', () => {
  it('proposes the content words, not the glue', () => {
    const keys = suggestKeyWords(PASSAGE);
    expect(keys).toContain('empfehlungen');
    expect(keys).toContain('kunden');
    expect(keys).not.toContain('aber');
    expect(keys).not.toContain('über');
  });

  it('proposes each word once and respects the cap', () => {
    const keys = suggestKeyWords(PASSAGE, 3);
    expect(keys).toHaveLength(3);
    expect(new Set(keys).size).toBe(3);
  });

  it('leaves out stage directions', () => {
    expect(suggestKeyWords('# Notiz mit Regieanweisung # Kunden.')).not.toContain('regieanweisung');
  });
});

describe('gradeGist', () => {
  const keys = ['kunden', 'zufrieden', 'empfehlungen'];

  it('passes a paraphrase that carries the substance', () => {
    const result = gradeGist(keys, 'Ihre Kunden sind zufrieden und kommen durch Empfehlungen');
    expect(result.coverage).toBe(1);
    expect(gistPassed(result)).toBe(true);
  });

  it('accepts a near form, because a paraphrase rarely inflects the same', () => {
    const result = gradeGist(['empfehlungen'], 'kommt alles über Empfehlung');
    expect(result.hits).toEqual(['empfehlungen']);
  });

  it('names what was left out', () => {
    const result = gradeGist(keys, 'Ihre Kunden sind zufrieden');
    expect(result.missed).toEqual(['empfehlungen']);
    expect(gistPassed(result)).toBe(false);
  });

  it('treats a passage without key words as passed - nothing was asked for', () => {
    expect(gradeGist([], 'egal was')).toEqual({ hits: [], missed: [], coverage: 1 });
  });
});
