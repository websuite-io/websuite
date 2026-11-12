import { existsSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { collectPages, fillPath, format, normalizePages, parseArgs, placeholders, summarize } from './a11y.mjs';

// In der veröffentlichten Kopie des Core (`websuite-io/modulstack`) gibt es WebSuite und ihre Module nicht.
const websuite = existsSync('products/websuite/product.json');

describe('Barrierefreiheit prüfen', () => {
  it('liest die Argumente', () => {
    expect(parseArgs(['http://localhost:5181/', '--user', 'a', '--password', 'b'])).toMatchObject({
      base: 'http://localhost:5181', user: 'a', password: 'b', themes: ['hell', 'dunkel'], widths: [390, 1280]
    });
    expect(parseArgs(['http://x:1', '--breiten', '390', '--themen', 'dunkel', '--nur', 'crm'])).toMatchObject({ widths: [390], themes: ['dunkel'], only: 'crm' });
    expect(() => parseArgs([])).toThrow(/Aufruf/);
    expect(() => parseArgs(['http://x:1', '--themen', 'grau'])).toThrow(/Thema/);
    expect(() => parseArgs(['http://x:1', '--zu'])).toThrow(/Unbekannte Option/);
  });

  it('Seiten als Pfad oder Eintrag, mit Platzhaltern für Kennungen', () => {
    expect(normalizePages('crm', ['/crm', { path: '/crm/x', name: 'X', click: 'button' }])).toEqual([
      { module: 'crm', path: '/crm', name: '/crm', click: '' },
      { module: 'crm', path: '/crm/x', name: 'X', click: 'button' }
    ]);
    expect(() => normalizePages('crm', ['crm'])).toThrow(/ohne Pfad/);
    expect(placeholders('/crm/organisation/{crm_organizations}/{x}')).toEqual(['crm_organizations', 'x']);
    expect(fillPath('/a/{t}', { t: 'a b' })).toBe('/a/a%20b');
    expect(fillPath('/a/{t}', { t: null })).toBeNull();
  });

  it('jede gemeldete Seite hat einen Pfad', () => {
    const pages = collectPages();
    expect(pages.some((p) => p.module === 'core' && p.path === '/')).toBe(true);
    expect(pages.every((p) => p.path.startsWith('/'))).toBe(true);
  });

  it.runIf(websuite)('ein Portal-Zugang prüft nur die Seiten seines Portals', () => {
    const pages = collectPages('kundenportal');
    expect(pages.some((p) => p.path === '/kundenportal/konto')).toBe(true);
    expect(pages.every((p) => p.module === 'kundenportal' && p.path.startsWith('/kundenportal'))).toBe(true);
    expect(collectPages('gibt-es-nicht')).toEqual([]);
  });

  it('fasst Funde nach Schwere zusammen', () => {
    const page = { module: 'crm', path: '/crm', name: 'CRM', click: '' };
    const runs = [
      { page, theme: 'hell', width: 390, violations: [{ id: 'color-contrast', impact: 'serious', help: 'Kontrast', helpUrl: '', nodes: [{ target: ['.a'] }, { target: ['.b'] }] }] },
      { page, theme: 'dunkel', width: 390, violations: [
        { id: 'color-contrast', impact: 'serious', help: 'Kontrast', helpUrl: '', nodes: [{ target: ['.a'] }] },
        { id: 'region', impact: 'moderate', help: 'Regionen', helpUrl: '', nodes: [{ target: ['main'] }] }
      ] }
    ];
    const summary = summarize(runs);
    expect(summary.byImpact).toEqual({ critical: 0, serious: 3, moderate: 1, minor: 0 });
    expect(summary.severe).toBe(3);
    expect(summary.rules[0]).toMatchObject({ id: 'color-contrast', nodes: 3, where: [{ page: 'CRM', at: ['dunkel 390', 'hell 390'] }] });
    const text = format(summary, { pages: 1, runs: 2 });
    expect(text).toMatch(/\[serious\] color-contrast/);
    expect(text).not.toMatch(/\[moderate\]/);
    expect(text).toMatch(/1 leichtere Regeln.*region/);
    expect(format(summarize([]), {})).toMatch(/Keine schweren Funde/);
  });
});
