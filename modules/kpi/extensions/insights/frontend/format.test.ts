import { describe, expect, it } from 'vitest';
import { formatCell, formatNumber, toNumber } from './format';

describe('Zahlen aus Insights', () => {
  it('liest Zahlen aus Text und lässt anderes leer', () => {
    expect(toNumber('12.5')).toBe(12.5);
    expect(toNumber('')).toBeNull();
    expect(toNumber('abc')).toBeNull();
    expect(toNumber(Infinity)).toBeNull();
  });

  it('formatiert eine Kennzahl wie in Insights eingestellt', () => {
    const column = { prefix: '€ ', suffix: ' netto', decimal: 2, shorten: false };
    expect(formatNumber(column, 1234.5, 'de')).toBe('€ 1.234,50 netto');
    expect(formatNumber({ ...column, prefix: '', suffix: '', shorten: true }, 1_500_000, 'en')).toBe('1.5M');
    expect(formatNumber(column, null, 'de')).toBe('–');
  });

  it('zeigt Zellen nach Typ', () => {
    expect(formatCell(1234.567, 'Decimal', 'de')).toBe('1.234,57');
    expect(formatCell(null, 'String', 'de')).toBe('–');
    expect(formatCell('<b>x</b>', 'String', 'de')).toBe('<b>x</b>');
  });
});
