import { describe, expect, it } from 'vitest';
import { docsStart, tabHref } from './docsUrl.ts';

describe('Seite der Doku aus ?seite=', () => {
  it('öffnet ohne Angabe die Startseite', () => {
    expect(docsStart(null)).toBe('/docs/');
    expect(docsStart('')).toBe('/docs/');
  });

  it('öffnet die genannte Seite, auch mit führendem Schrägstrich und Anker', () => {
    expect(docsStart('module/crm/')).toBe('/docs/module/crm/');
    expect(docsStart('/module/crm/')).toBe('/docs/module/crm/');
    expect(docsStart('module/crm/roadmap/#neu-in-dieser-version')).toBe('/docs/module/crm/roadmap/#neu-in-dieser-version');
  });

  it('bleibt in der Doku, wenn ein Verweis mit .. herausführen will', () => {
    expect(docsStart('../api/auth/me')).toBe('/docs/');
    expect(docsStart('module/../../einstellungen')).toBe('/docs/');
    expect(docsStart('module/%2e%2e/%2E%2E/api')).toBe('/docs/');
    expect(docsStart('..\\..\\api')).toBe('/docs/');
  });

  it('macht aus einer fremden Adresse keine Seite der Doku', () => {
    expect(docsStart('//example.org/x')).toBe('/docs/example.org/x');
    expect(docsStart('https://example.org/')).toBe('/docs/');
    expect(docsStart('javascript:alert(1)')).toBe('/docs/');
  });
});

describe('In neuem Tab öffnen', () => {
  it('nimmt die Seite im iFrame, wenn sie zur Doku gehört', () => {
    expect(tabHref('/docs/module/crm/', '/docs/')).toBe('/docs/module/crm/');
  });

  it('nimmt sonst die Startadresse', () => {
    expect(tabHref('', '/docs/module/')).toBe('/docs/module/');
    expect(tabHref('/login', '/docs/')).toBe('/docs/');
    expect(tabHref(undefined, '/docs/')).toBe('/docs/');
  });
});
