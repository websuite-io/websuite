import { describe, expect, it } from 'vitest';
import { matchTemplates, shortcutQuery } from './templates';

const items = [
  { id: '1', name: 'Begrüßung', shortcut: 'hallo', body: 'Hallo {vorname}' },
  { id: '2', name: 'Hallo Drucker', shortcut: 'druck', body: 'x' },
  { id: '3', name: 'Abschluss', shortcut: '', body: 'y' }
];

describe('Textbausteine', () => {
  it('„/kürzel“ allein im Feld', () => {
    expect(shortcutQuery('/hallo')).toBe('hallo');
    expect(shortcutQuery('/')).toBe('');
    expect(shortcutQuery('Text /hallo')).toBeNull();
    expect(shortcutQuery('/hallo welt')).toBeNull();
    expect(shortcutQuery('/a\n')).toBeNull();
  });

  it('genaues Kürzel zuerst, dann Name und Teil des Kürzels', () => {
    expect(matchTemplates(items, 'hallo').map((i) => i.id)).toEqual(['1', '2']);
    expect(matchTemplates(items, 'dru').map((i) => i.id)).toEqual(['2']);
    expect(matchTemplates(items, '').length).toBe(3);
    expect(matchTemplates(items, 'ABSCH').map((i) => i.id)).toEqual(['3']);
  });
});
