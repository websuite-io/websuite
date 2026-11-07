import { describe, expect, it } from 'vitest';
import { formatNumber, formatParams } from './numbers';

/** Die Striche sind nur Anzeige - kopiert, gespeichert und verlinkt wird die Nummer ohne sie. */
describe('formatNumber', () => {
  it('setzt Striche zwischen die Glieder', () => {
    expect(formatNumber('O3305PR1T1')).toBe('O3305-PR1-T1');
    expect(formatNumber('O13398P1002PR8T3')).toBe('O13398-P1002-PR8-T3');
    expect(formatNumber('O13418PR4')).toBe('O13418-PR4');
  });

  it('lässt ein einzelnes Glied, wie es ist', () => {
    expect(formatNumber('O13418')).toBe('O13418');
    expect(formatNumber('P1001')).toBe('P1001');
  });

  it('lässt das Kurzzeichen des Unternehmens stehen', () => {
    expect(formatNumber('OM-O3305PR1T1')).toBe('OM-O3305-PR1-T1');
    expect(formatNumber('OM-T12')).toBe('OM-T12');
  });

  it('lässt fremde Formen unverändert', () => {
    expect(formatNumber('ACC-SINV-2026-0001')).toBe('ACC-SINV-2026-0001');
    expect(formatNumber('KD-12')).toBe('KD-12');
    expect(formatNumber('12')).toBe('12');
    expect(formatNumber('O12 PR1')).toBe('O12 PR1');
    expect(formatNumber('')).toBe('');
    expect(formatNumber(null)).toBe('');
    expect(formatNumber(undefined)).toBe('');
  });
});

describe('formatParams', () => {
  it('setzt Striche in Nummern der Platzhalter, sonst nichts', () => {
    expect(formatParams({ number: 'O3305PR1T1', title: 'V2', project: 'O3305PR1', count: 3 })).toEqual({
      number: 'O3305-PR1-T1',
      title: 'V2',
      project: 'O3305-PR1',
      count: 3
    });
    expect(formatParams(undefined)).toBeUndefined();
  });
});
