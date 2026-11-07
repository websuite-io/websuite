import { describe, expect, it } from 'vitest';
import { HOST_PATTERN, SHORT_PATTERN, companyColor, portalColors, readableOnWhite, shortOf } from './companies.ts';

describe('Unternehmen', () => {
  it('nimmt Farben nur als Token oder Hex', () => {
    expect(companyColor('series-3')).toBe('var(--series-3)');
    expect(companyColor('#1a2b3c')).toBe('#1a2b3c');
    expect(companyColor('red; background: url(x)')).toBe('var(--series-1)');
    expect(companyColor(undefined)).toBe('var(--series-1)');
  });

  it('macht ein Kurzzeichen aus dem Namen - wie der Server', () => {
    expect(shortOf('WebSuite')).toBe('WS');
    expect(shortOf('OpenMoto')).toBe('OM');
    expect(shortOf('bit-tag')).toBe('BIT');
    expect(shortOf('')).toBe('');
    expect(SHORT_PATTERN.test('BT')).toBe(true);
    expect(SHORT_PATTERN.test('B')).toBe(false);
  });

  it('prüft die Portal-Adresse grob', () => {
    expect(HOST_PATTERN.test('portal.openmoto.de')).toBe(true);
    expect(HOST_PATTERN.test('localhost')).toBe(false);
    expect(HOST_PATTERN.test('https://portal.de')).toBe(false);
    expect(HOST_PATTERN.test('-a.de')).toBe(false);
  });

  it('macht aus der Farbe fürs Portal nur Variablen - und eine lesbare Schrift', () => {
    expect(portalColors('series-4')).toEqual({ '--brand': 'var(--series-4)', '--brand-dark': 'var(--series-4)', '--primary-foreground': 'oklch(1 0 0)' });
    expect(portalColors('#0A7F5A')?.['--brand']).toBe('#0a7f5a');
    expect(portalColors('#0a7f5a')?.['--primary-foreground']).toBe('oklch(1 0 0)');
    expect(portalColors('#ffe066')?.['--primary-foreground']).toBe('oklch(0.21 0.034 264.665)');
    expect(portalColors('red; background: url(x)')).toBeNull();
    expect(portalColors('#fff')).toBeNull();
    expect(portalColors(null)).toBeNull();
  });

  it('dunkelt eine Portalfarbe ab, auf der weiße Schrift zu schwach ist (Core 1.3.8)', () => {
    const colors = portalColors('#0077ed')!;
    expect(colors['--brand']).not.toBe('#0077ed');
    expect(colors['--brand']).toBe(readableOnWhite('#0077ed'));
    expect(colors['--brand-dark']).toBe('#0077ed');
    expect(readableOnWhite('#1d4ed8')).toBe('#1d4ed8');
  });
});
