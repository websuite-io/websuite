import { describe, expect, it } from 'vitest';
import { cleanGroups, linkLabel, move, normalizeGroups } from './bookmarks';

describe('Lesezeichen', () => {
  it('liest Gruppen tolerant und lässt Fremdes weg', () => {
    expect(normalizeGroups(undefined)).toEqual([]);
    expect(normalizeGroups([{ title: ' Buchhaltung ', links: [{ title: 'Qonto', url: 'https://app.qonto.com', extra: 1 }, null] }, 'x'])).toEqual([
      { title: 'Buchhaltung', links: [{ title: 'Qonto', url: 'https://app.qonto.com' }, { title: '', url: '' }] },
      { title: '', links: [] }
    ]);
  });

  it('nennt einen Link ohne Titel nach seinem Host', () => {
    expect(linkLabel({ title: '', url: 'https://www.lexoffice.de/login' })).toBe('lexoffice.de');
    expect(linkLabel({ title: 'Lexware', url: 'https://x.de' })).toBe('Lexware');
  });

  it('verschiebt innerhalb der Liste und sonst nicht', () => {
    expect(move(['a', 'b', 'c'], 0, 2)).toEqual(['b', 'c', 'a']);
    expect(move(['a', 'b'], 1, 5)).toEqual(['a', 'b']);
  });

  it('speichert nur Links mit Adresse aus dem Web - kein javascript:', () => {
    expect(
      cleanGroups([
        { title: 'A', links: [{ title: 'x', url: 'javascript:alert(1)' }, { title: 'y', url: 'https://y.de' }] },
        { title: ' ', links: [] }
      ])
    ).toEqual([{ title: 'A', links: [{ title: 'y', url: 'https://y.de' }] }]);
  });
});
