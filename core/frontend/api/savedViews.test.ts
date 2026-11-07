import { describe, expect, it } from 'vitest';
import { LIST_KEY, isActive, viewQuery } from './savedViews';

describe('gespeicherte Ansichten', () => {
  it('vergleicht Adressen ohne Seite und Reihenfolge', () => {
    expect(viewQuery(new URLSearchParams('sort=-name&status=open&seite=3'))).toBe(
      viewQuery(new URLSearchParams('status=open&sort=-name'))
    );
  });

  it('erkennt die offene Ansicht an Adresse und Spalten', () => {
    const view = { list: 'tickets', name: 'Offen', query: 'status=open', hidden: ['b', 'a'] };
    expect(isActive(view, 'status=open', ['a', 'b'])).toBe(true);
    expect(isActive(view, 'status=open', ['a'])).toBe(false);
    expect(isActive(view, 'status=done', ['a', 'b'])).toBe(false);
  });

  it('nur saubere Schlüssel haben Ansichten - wie am Server', () => {
    expect(LIST_KEY.test('crm-organizations-list')).toBe(true);
    expect(LIST_KEY.test('crm-nocodb-a b')).toBe(false);
  });
});
