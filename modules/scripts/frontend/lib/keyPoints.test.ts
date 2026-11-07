import { describe, it, expect } from 'vitest';
import {
  addKeyPoint,
  cleanKeyPoints,
  moveKeyPoint,
  removeKeyPointAt,
  revealOneMore,
  setKeyPoint,
  MAX_KEY_POINTS
} from './keyPoints';

describe('Stichpunkte', () => {
  it('erlaubt zwei gleichlautende - anders als ein Tag', () => {
    expect(cleanKeyPoints(['Name nennen', 'Name nennen'])).toHaveLength(2);
  });

  it('wirft leere Zeilen weg und lässt die Reihenfolge stehen', () => {
    expect(cleanKeyPoints(['  erst  der   Name ', '', '   ', 'dann der Grund'])).toEqual([
      'erst der Name',
      'dann der Grund'
    ]);
  });

  it('nimmt null und undefined - alte Abschnitte haben das Feld nicht', () => {
    expect(cleanKeyPoints(null)).toEqual([]);
    expect(cleanKeyPoints(undefined)).toEqual([]);
  });

  it('ändert einen, ohne die anderen anzufassen', () => {
    expect(setKeyPoint(['a', 'b'], 1, 'neu')).toEqual(['a', 'neu']);
    expect(setKeyPoint(['a', 'b'], 5, 'neu')).toEqual(['a', 'b']);
  });

  it('entfernt genau den an dieser Stelle, auch bei Gleichnamigen', () => {
    expect(removeKeyPointAt(['a', 'a', 'b'], 0)).toEqual(['a', 'b']);
  });

  it('verschiebt um eine Stelle und tut am Rand nichts', () => {
    expect(moveKeyPoint(['a', 'b', 'c'], 2, 1)).toEqual(['a', 'c', 'b']);
    expect(moveKeyPoint(['a', 'b', 'c'], 0, -1)).toEqual(['a', 'b', 'c']);
    expect(moveKeyPoint(['a', 'b', 'c'], 2, 3)).toEqual(['a', 'b', 'c']);
  });

  it('deckt einen auf und nie mehr, als es gibt', () => {
    expect(revealOneMore(0, 2)).toBe(1);
    expect(revealOneMore(2, 2)).toBe(2);
    expect(revealOneMore(0, 0)).toBe(0);
  });

  it('nimmt nicht mehr als MAX_KEY_POINTS auf', () => {
    const full = Array.from({ length: MAX_KEY_POINTS }, (_, i) => `p${i}`);
    expect(addKeyPoint(full)).toHaveLength(MAX_KEY_POINTS);
    expect(addKeyPoint(['a'])).toEqual(['a', '']);
  });
});
