import { describe, expect, it } from 'vitest';
import { helpPageFor, helpPathMatches, type ModuleEntry } from './registry';

describe('Hilfe-Verweis je Modul (Core 1.3.8)', () => {
  const entry = {
    id: 'scripts',
    help: {
      '/scripts': 'module/skript/hilfe/',
      '/scripts/team': 'module/skript/hilfe/#team',
      '/scripts/*/practice': 'module/skript/hilfe/#lernplan'
    }
  } as unknown as ModuleEntry;

  it('nimmt den längsten passenden Pfad', () => {
    expect(helpPageFor([entry], '/scripts')).toBe('module/skript/hilfe/');
    expect(helpPageFor([entry], '/scripts/team')).toBe('module/skript/hilfe/#team');
    expect(helpPageFor([entry], '/scripts/abc/practice')).toBe('module/skript/hilfe/#lernplan');
    expect(helpPageFor([entry], '/scripts/abc/edit')).toBe('module/skript/hilfe/');
  });

  it('ohne passenden Eintrag keine Hilfe', () => {
    expect(helpPageFor([entry], '/crm')).toBeNull();
    expect(helpPathMatches('/scripts', '/scriptsx')).toBe(false);
  });
});
