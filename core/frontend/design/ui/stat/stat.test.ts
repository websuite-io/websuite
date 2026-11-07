import { describe, expect, it } from 'vitest';
import { change, formatDelta, tone } from './stat';

describe('Kennzahl', () => {
  it('rechnet die Veränderung in Prozent, ohne Vergleich null', () => {
    expect(change(127, 102)).toBe(25);
    expect(change(80, 100)).toBe(-20);
    expect(change(5, 0)).toBeNull();
    expect(change(null, 3)).toBeNull();
  });

  it('liest sie nach dem, was besser ist', () => {
    expect(tone(24)).toBe('good');
    expect(tone(-3)).toBe('bad');
    expect(tone(-3, 'down')).toBe('good');
    expect(tone(0)).toBe('neutral');
    expect(tone(null)).toBe('neutral');
  });

  it('zeigt sie mit Vorzeichen', () => {
    expect(formatDelta(24)).toBe('+24 %');
    expect(formatDelta(-3)).toBe('−3 %');
    expect(formatDelta(0)).toBe('±0 %');
    expect(formatDelta(null)).toBe('–');
    expect(formatDelta(1200, 'en')).toBe('+1,200 %');
  });
});
