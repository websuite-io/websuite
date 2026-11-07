import { describe, expect, it } from 'vitest';
import { daysUntil, dueLabel, dueTone } from './deck';

describe('Fälligkeit von Deck-Karten', () => {
  const now = new Date(2026, 9, 26, 23, 30);

  it('zählt Kalendertage, nicht 24 Stunden', () => {
    expect(daysUntil(new Date(2026, 9, 27, 0, 15).toISOString(), now)).toBe(1);
    expect(daysUntil(new Date(2026, 9, 26, 8, 0).toISOString(), now)).toBe(0);
    expect(daysUntil(new Date(2026, 9, 24, 8, 0).toISOString(), now)).toBe(-2);
  });

  it('färbt nach Abstand', () => {
    expect([-1, 0, 2, 9].map(dueTone)).toEqual(['overdue', 'today', 'soon', 'later']);
  });

  it('sagt es in der Sprache der Oberfläche', () => {
    expect(dueLabel(0, 'de')).toBe('heute');
    expect(dueLabel(3, 'de')).toBe('in 3 Tagen');
    expect(dueLabel(-1, 'en')).toBe('yesterday');
  });
});
