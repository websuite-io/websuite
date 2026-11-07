import { describe, expect, it } from 'vitest';
import { SHORTCUTS, cycleWindow, isChord, isEditable, matchShortcut, nudge, type KeyLike } from './shortcuts';

function key(code: string, extra: Partial<KeyLike> = {}): KeyLike {
  return { key: code.replace(/^Key/, '').toLowerCase(), code, altKey: true, shiftKey: true, ctrlKey: false, metaKey: false, ...extra };
}

describe('Tastenkürzel', () => {
  it('Alt+Umschalt mit Buchstaben und Pfeilen', () => {
    expect(matchShortcut(key('KeyN'))).toBe('next');
    expect(matchShortcut(key('KeyP'))).toBe('previous');
    expect(matchShortcut(key('KeyW'))).toBe('close');
    expect(matchShortcut(key('ArrowLeft'))).toBe('snapLeft');
    expect(matchShortcut(key('ArrowRight'))).toBe('snapRight');
    expect(matchShortcut(key('ArrowUp'))).toBe('maximize');
    expect(matchShortcut(key('ArrowDown'))).toBe('minimize');
    expect(matchShortcut(key('KeyM'))).toBe('move');
  });

  it('am Mac zählt die Taste, nicht das Zeichen, das Wahl+Umschalt schreibt', () => {
    expect(matchShortcut({ ...key('KeyN'), key: '˜' })).toBe('next');
  });

  it('nicht ohne Umschalt, nicht mit Strg oder Befehl - die gehören dem Browser', () => {
    expect(matchShortcut(key('ArrowLeft', { shiftKey: false }))).toBeNull(); // Alt+Pfeil = Zurück
    expect(matchShortcut(key('KeyW', { ctrlKey: true }))).toBeNull(); // Strg+W schließt den Tab
    expect(matchShortcut(key('KeyN', { metaKey: true }))).toBeNull();
    expect(matchShortcut(key('KeyN', { altKey: false }))).toBeNull();
    expect(matchShortcut(key('KeyX'))).toBeNull();
  });

  it('? öffnet die Übersicht, egal welche Tastatur', () => {
    expect(matchShortcut({ key: '?', code: 'Minus', altKey: false, shiftKey: true, ctrlKey: false, metaKey: false })).toBe('overview');
    expect(matchShortcut({ key: '?', code: 'Slash', altKey: false, shiftKey: true, ctrlKey: true, metaKey: false })).toBeNull();
  });

  it('weitergereicht wird nur Alt+Umschalt, nicht ?', () => {
    expect(isChord(key('KeyN'))).toBe(true);
    expect(isChord({ key: '?', code: 'Slash', altKey: false, shiftKey: true, ctrlKey: false, metaKey: false })).toBe(false);
  });

  it('jedes Kürzel steht in der Übersicht', () => {
    const actions = SHORTCUTS.map((s) => s.action);
    expect(new Set(actions).size).toBe(actions.length);
    expect(actions).toContain('overview');
  });
});

describe('Eingabefelder', () => {
  const el = (tagName: string, extra: Record<string, unknown> = {}) => ({ tagName, getAttribute: () => null, ...extra });

  it('Text nimmt, was tippt', () => {
    expect(isEditable(el('INPUT', { type: 'text' }))).toBe(true);
    expect(isEditable(el('INPUT', { type: 'search' }))).toBe(true);
    expect(isEditable(el('TEXTAREA'))).toBe(true);
    expect(isEditable(el('SELECT'))).toBe(true);
    expect(isEditable(el('DIV', { isContentEditable: true }))).toBe(true);
    expect(isEditable({ tagName: 'DIV', getAttribute: (n: string) => (n === 'role' ? 'combobox' : null) })).toBe(true);
  });

  it('Knöpfe und Häkchen nicht', () => {
    expect(isEditable(el('BUTTON'))).toBe(false);
    expect(isEditable(el('INPUT', { type: 'checkbox' }))).toBe(false);
    expect(isEditable(el('BODY'))).toBe(false);
    expect(isEditable(null)).toBe(false);
  });
});

describe('Nächstes Fenster', () => {
  const ids = ['a', 'b', 'c'];

  it('vom vorderen weiter, am Ende von vorn', () => {
    expect(cycleWindow(ids, 'a', 1)).toBe('b');
    expect(cycleWindow(ids, 'c', 1)).toBe('a');
    expect(cycleWindow(ids, 'a', -1)).toBe('c');
  });

  it('ist keins vorn (alle minimiert), das erste oder letzte', () => {
    expect(cycleWindow(ids, undefined, 1)).toBe('a');
    expect(cycleWindow(ids, undefined, -1)).toBe('c');
  });

  it('ohne Fenster keins', () => {
    expect(cycleWindow([], 'a', 1)).toBeNull();
  });
});

describe('Mit der Tastatur verschieben', () => {
  const rect = { x: 100, y: 100, width: 800, height: 600 };

  it('Pfeile verschieben, mit Umschalt ändern sie die Größe', () => {
    expect(nudge(rect, 'ArrowLeft', false)).toEqual({ ...rect, x: 84 });
    expect(nudge(rect, 'ArrowDown', false)).toEqual({ ...rect, y: 116 });
    expect(nudge(rect, 'ArrowRight', true)).toEqual({ ...rect, width: 816 });
    expect(nudge(rect, 'ArrowUp', true)).toEqual({ ...rect, height: 584 });
  });

  it('andere Tasten tun nichts', () => {
    expect(nudge(rect, 'Enter', false)).toBeNull();
  });
});
