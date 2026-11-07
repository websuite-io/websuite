import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import { House, Settings } from '@lucide/svelte';
import SideList from './SideList.svelte';
import { activeItemId, dropIndex, hasMenu, keyIndex, reorder, type SideItem } from './sideList.ts';

const plain: SideItem[] = [
  { id: 'a', label: 'Start', href: '/a', icon: House },
  { id: 'b', label: 'Einstellungen', href: '/b', icon: Settings }
];

describe('Seitenleiste: Menü je Eintrag (Core 1.3.8)', () => {
  it('hat nur ein Menü, wenn es etwas zu tun gibt', () => {
    expect(hasMenu(plain[0], false)).toBe(false);
    expect(hasMenu(plain[0], true)).toBe(true);
    expect(hasMenu({ ...plain[0], onrename: () => {} }, false)).toBe(true);
    expect(hasMenu({ ...plain[0], menu: [{ label: 'X', onselect: () => {} }] }, false)).toBe(true);
    expect(hasMenu({ ...plain[0], locked: true, onrename: () => {} }, true)).toBe(false);
  });

  it('rechnet die Stelle beim Ablegen', () => {
    // nach unten: über Zeile 2, obere Hälfte → Stelle 1
    expect(dropIndex(0, 2, false)).toBe(1);
    expect(dropIndex(0, 2, true)).toBe(2);
    // nach oben
    expect(dropIndex(3, 1, false)).toBe(1);
    expect(dropIndex(3, 1, true)).toBe(2);
    // auf sich selbst oder direkt daneben ohne Wirkung
    expect(dropIndex(1, 1, false)).toBeNull();
    expect(dropIndex(1, 0, true)).toBeNull();
  });

  it('verschiebt mit Alt + Pfeil, nicht über den Rand', () => {
    expect(keyIndex('ArrowUp', 1, 3)).toBe(0);
    expect(keyIndex('ArrowDown', 1, 3)).toBe(2);
    expect(keyIndex('ArrowUp', 0, 3)).toBeNull();
    expect(keyIndex('ArrowDown', 2, 3)).toBeNull();
    expect(keyIndex('Enter', 1, 3)).toBeNull();
  });

  it('ordnet um, ohne die Liste zu ändern', () => {
    const list = ['a', 'b', 'c'];
    expect(reorder(list, 0, 2)).toEqual(['b', 'c', 'a']);
    expect(reorder(list, 2, 0)).toEqual(['c', 'a', 'b']);
    expect(reorder(list, 0, 5)).toBe(list);
    expect(list).toEqual(['a', 'b', 'c']);
  });

  it('bleibt ohne Menü wie bisher', () => {
    const html = render(SideList, { props: { items: plain, label: 'Test' } }).body;
    expect(html).not.toContain('aria-haspopup');
    expect(html).not.toContain('draggable');
    expect(activeItemId([{ items: plain }], '/b/x')).toBe('b');
  });

  it('zeigt den ⋯-Knopf und macht die Zeilen ziehbar', () => {
    const items = [{ ...plain[0], onrename: () => {} }, plain[1]];
    const html = render(SideList, { props: { items, label: 'Test', onreorder: () => {} } }).body;
    expect(html).toContain('Aktionen für „Start“');
    expect(html).toContain('draggable="true"');
    expect(html).toContain('aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown"');
  });
});
