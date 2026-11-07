import { describe, expect, it } from 'vitest';
import { categoryKey } from './routing';

describe('Schlüssel einer Kategorie', () => {
  it('aus dem Namen, eindeutig', () => {
    expect(categoryKey('Drucker & Scanner')).toBe('drucker-scanner');
    expect(categoryKey('Größe ändern')).toBe('groesse-aendern');
    expect(categoryKey('Café')).toBe('cafe');
    expect(categoryKey('!!!')).toBe('kategorie');
    expect(categoryKey('Rechnung', new Set(['rechnung']))).toBe('rechnung-2');
  });
});
