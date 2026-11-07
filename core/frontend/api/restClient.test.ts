import { describe, expect, it } from 'vitest';
import { restClient } from './restClient';

/** Was der Builder auf die Leitung schreibt - der Server versteht genau das. */
function query(build: (q: ReturnType<typeof restClient.from>) => unknown) {
  const q = restClient.from('crm_leads');
  build(q);
  return decodeURIComponent((q as unknown as { queryString(x: boolean): string }).queryString(true));
}

describe('restClient: Filter, Suche, Blättern', () => {
  it('serialisiert die Vergleiche', () => {
    expect(query((q) => q.gte('a', 1).lte('a', 5).gt('b', 'x').lt('c', 2).neq('d', null))).toBe(
      '?a=gte.1&a=lte.5&b=gt.x&c=lt.2&d=neq.null'
    );
  });

  it('ilike ist ein Teilstring ohne Muster', () => {
    expect(query((q) => q.ilike('name', 'Müller'))).toBe('?name=ilike.Müller');
  });

  it('Suche, Sortierung, Blättern und Gesamtzahl', () => {
    expect(
      query((q) => q.select('*', { count: 'exact' }).search(' acme ').order('name').range(20, 39))
    ).toBe('?q=acme&order=name.asc&offset=20&limit=20&count=exact');
  });

  it('ohne Blättern kein offset', () => {
    expect(query((q) => q.range(0, 9))).toBe('?limit=10');
  });
});
