import { describe, it, expect } from 'vitest';
import { isFiller, countFillers, withoutFillers, fillerBreakdown } from './fillers';

describe('isFiller', () => {
  it('recognises filler regardless of case and punctuation', () => {
    expect(isFiller('Ähm')).toBe(true);
    expect(isFiller('also,')).toBe(true);
    expect(isFiller('GENAU')).toBe(true);
  });

  it('leaves ordinary words alone', () => {
    expect(isFiller('Empfehlungen')).toBe(false);
    expect(isFiller('')).toBe(false);
    expect(isFiller('   ')).toBe(false);
  });
});

describe('countFillers / withoutFillers', () => {
  const heard = ['ähm', 'Webseite', 'also', 'ähm', 'Kundendienst'];

  it('splits the leftovers into filler and real slips', () => {
    expect(countFillers(heard)).toBe(3);
    expect(withoutFillers(heard)).toEqual(['Webseite', 'Kundendienst']);
  });

  it('adds up to the whole', () => {
    expect(countFillers(heard) + withoutFillers(heard).length).toBe(heard.length);
  });
});

describe('fillerBreakdown', () => {
  it('names the habit, most frequent first', () => {
    expect(fillerBreakdown(['also', 'ähm', 'also', 'genau', 'also'])).toEqual([
      { word: 'also', count: 3 },
      { word: 'ähm', count: 1 },
      { word: 'genau', count: 1 }
    ]);
  });
});
