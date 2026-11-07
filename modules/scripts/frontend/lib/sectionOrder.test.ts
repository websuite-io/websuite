import { describe, it, expect } from 'vitest';
import { insertAt, moveTo, renumber, changedOrder, splitText } from './sectionOrder';

const list = (...ids: string[]) =>
  ids.map((id, index) => ({ id, section_order: index + 1 }));

describe('insertAt', () => {
  it('puts a passage between two others', () => {
    const after = insertAt(list('a', 'b', 'c'), { id: 'neu', section_order: 0 }, 1);
    expect(after.map((s) => s.id)).toEqual(['a', 'neu', 'b', 'c']);
  });

  it('inserts before the first and after the last', () => {
    const items = list('a', 'b');
    const item = { id: 'neu', section_order: 0 };
    expect(insertAt(items, item, 0).map((s) => s.id)).toEqual(['neu', 'a', 'b']);
    expect(insertAt(items, item, 2).map((s) => s.id)).toEqual(['a', 'b', 'neu']);
  });

  it('clamps rather than losing the passage', () => {
    const item = { id: 'neu', section_order: 0 };
    expect(insertAt(list('a'), item, 99).map((s) => s.id)).toEqual(['a', 'neu']);
    expect(insertAt(list('a'), item, -5).map((s) => s.id)).toEqual(['neu', 'a']);
  });
});

describe('moveTo', () => {
  it('moves one place up and down', () => {
    expect(moveTo(list('a', 'b', 'c'), 1, 0).map((s) => s.id)).toEqual(['b', 'a', 'c']);
    expect(moveTo(list('a', 'b', 'c'), 1, 2).map((s) => s.id)).toEqual(['a', 'c', 'b']);
  });

  it('moves across the whole list in one go', () => {
    expect(moveTo(list('a', 'b', 'c', 'd'), 0, 3).map((s) => s.id)).toEqual([
      'b',
      'c',
      'd',
      'a'
    ]);
    expect(moveTo(list('a', 'b', 'c', 'd'), 3, 0).map((s) => s.id)).toEqual([
      'd',
      'a',
      'b',
      'c'
    ]);
  });

  it('leaves the list alone when nothing moves', () => {
    const items = list('a', 'b');
    expect(moveTo(items, 1, 1)).toBe(items);
    expect(moveTo(items, 5, 0)).toBe(items);
  });

  it('keeps every passage - the commonest way to get this wrong', () => {
    const before = list('a', 'b', 'c', 'd', 'e');
    for (let from = 0; from < 5; from++) {
      for (let to = 0; to < 5; to++) {
        const after = moveTo(before, from, to);
        expect(after).toHaveLength(5);
        expect(new Set(after.map((s) => s.id)).size).toBe(5);
      }
    }
  });
});

describe('renumber', () => {
  it('makes section_order follow the list', () => {
    const shuffled = [
      { id: 'c', section_order: 3 },
      { id: 'a', section_order: 1 },
      { id: 'b', section_order: 2 }
    ];
    expect(renumber(shuffled)).toEqual([
      { id: 'c', section_order: 1 },
      { id: 'a', section_order: 2 },
      { id: 'b', section_order: 3 }
    ]);
  });

  it('leaves untouched rows identical, so nothing is written for them', () => {
    const items = list('a', 'b');
    const after = renumber(items);
    expect(after[0]).toBe(items[0]);
  });
});

describe('changedOrder', () => {
  it('reports only the rows that moved', () => {
    const before = list('a', 'b', 'c', 'd');
    const after = renumber(moveTo(before, 0, 1));

    // Swapping the first two touches two rows, not four.
    expect(changedOrder(before, after).map((s) => s.id).sort()).toEqual(['a', 'b']);
  });

  it('reports nothing when nothing moved', () => {
    const before = list('a', 'b', 'c');
    expect(changedOrder(before, renumber(before))).toEqual([]);
  });
});

describe('splitText', () => {
  it('splits at the offset and trims both halves', () => {
    const text = 'Erster Satz. Zweiter Satz.';
    expect(splitText(text, 12)).toEqual({ head: 'Erster Satz.', tail: 'Zweiter Satz.' });
  });

  it('refuses a split that would leave an empty passage', () => {
    expect(splitText('Nur ein Satz.', 0)).toBeNull();
    expect(splitText('Nur ein Satz.', 99)).toBeNull();
    expect(splitText('   ', 1)).toBeNull();
  });
});
