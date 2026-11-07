import { describe, expect, it } from 'vitest';
import type { StoreItem } from '#core/shell/store.ts';
import { itemLinks } from './look';

const item = (extra: Partial<StoreItem>): StoreItem => ({ key: 'kunde', kind: 'module', label: 'Kunde', summary: '', state: 'available', ...extra });

describe('Links aus fremden Daten', () => {
  it('nimmt nur sichere Adressen (Katalog und Repository sind fremd)', () => {
    // Sicherheit: vor Store 0.2 stand die Webseite aus dem Katalog roh im href.
    expect(itemLinks(item({ homepage: 'javascript:alert(1)' })).homepage).toBeUndefined();
    expect(itemLinks(item({ origin: { kind: 'catalog', url: 'javascript:alert(1)' } })).origin).toBeUndefined();
    expect(itemLinks(item({ homepage: 'https://example.org/kunde' })).homepage).toBe('https://example.org/kunde');
    expect(itemLinks(item({ origin: { kind: 'git', url: 'https://github.com/anna/kunde' } })).origin).toBe('https://github.com/anna/kunde');
  });

  it('verlinkt keine Herkunft bei Modulen des Produkts', () => {
    expect(itemLinks(item({ bundled: true, origin: { kind: 'builtin' } })).origin).toBeUndefined();
  });
});
