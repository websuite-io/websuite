import { describe, expect, it } from 'vitest';
import { matchesSearch, normalizeQuery } from './scriptSearch';

describe('scriptSearch', () => {
  it('findet im Titel, in der Beschreibung und in den Tags, ohne Groß/Klein', () => {
    const script = { title: 'Kaltakquise', description: 'Für den Vertrieb', tags: ['Neukunden'] };
    expect(matchesSearch(script, normalizeQuery('  KALT '))).toBe(true);
    expect(matchesSearch(script, 'vertrieb')).toBe(true);
    expect(matchesSearch(script, 'neukunden')).toBe(true);
    expect(matchesSearch(script, 'rückruf')).toBe(false);
  });

  it('leere Suche trifft alles', () => {
    expect(matchesSearch({ title: 'x', tags: [] }, normalizeQuery('   '))).toBe(true);
  });
});
