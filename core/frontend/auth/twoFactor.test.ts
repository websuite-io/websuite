import { describe, expect, it } from 'vitest';
import { cleanSecondFactor, groupSecret, isCompleteSecondFactor, needsSecondFactor, qrPath } from './twoFactor';

describe('zweiter Faktor', () => {
  it('erkennt die Antwort „jetzt der Code aus der App“', () => {
    expect(needsSecondFactor({ two_factor: true })).toBe(true);
    expect(needsSecondFactor({ two_factor: { enabled: true } })).toBe(false);
    expect(needsSecondFactor({ username: 'x' })).toBe(false);
    expect(needsSecondFactor(null)).toBe(false);
  });

  it('nimmt nur sechs Ziffern oder einen Wiederherstellungscode', () => {
    expect(cleanSecondFactor('123 456 7', false)).toBe('123456');
    expect(isCompleteSecondFactor('123456', false)).toBe(true);
    expect(isCompleteSecondFactor('12345', false)).toBe(false);
    expect(cleanSecondFactor('ABCD-efgh-jkmn-pqrs!', true)).toBe('abcd-efgh-jkmn-pqrs');
    expect(isCompleteSecondFactor('abcd-efgh-jkmn-pqrs', true)).toBe(true);
    expect(isCompleteSecondFactor('abcd-efgh', true)).toBe(false);
  });

  it('gruppiert das Geheimnis zum Abtippen', () => {
    expect(groupSecret('ABCDEFGHIJ')).toBe('ABCD EFGH IJ');
  });

  it('zeichnet den QR-Code als Pfad mit Rand', () => {
    const qr = qrPath('otpauth://totp/A:b?secret=ABC&issuer=A');
    expect(qr.size).toBeGreaterThan(21 + 7);
    expect(qr.d.startsWith('M')).toBe(true);
    // Der Rand von vier Modulen bleibt leer.
    expect(qr.d).not.toMatch(/(^|z)M[0-3] /);
  });
});
