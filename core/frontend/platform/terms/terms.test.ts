import { describe, expect, it } from 'vitest';
import { translate, validOverrides, type Catalog } from '#core/i18n/translate.ts';
import {
  buildEntries,
  changesFor,
  checkOwn,
  countWord,
  parseTermsYaml,
  planReplace,
  replaceWord,
  searchEntries,
  toTermsYaml
} from './terms';

const catalog: Catalog = {
  de: {
    'tickets.title': 'Anliegen',
    'tickets.count': '{count} Anliegen offen',
    'tickets.hint': 'Neue anliegen kommen per Mail.',
    'tickets.compound': 'Anliegensliste',
    'crm.title': 'Organisationen',
    'auth.welcome': 'Willkommen bei {brand}'
  },
  en: {
    'tickets.title': 'Requests',
    'tickets.count': '{count} requests open',
    'tickets.hint': 'New requests arrive by mail.',
    'tickets.compound': 'Request list',
    'crm.title': 'Organizations',
    'auth.welcome': 'Welcome to {brand}'
  }
};
const owners = new Map([
  ['tickets.title', 'tickets'],
  ['tickets.count', 'tickets'],
  ['tickets.hint', 'tickets'],
  ['tickets.compound', 'tickets'],
  ['crm.title', 'crm']
]);

describe('Platzhalter', () => {
  it('ein eigener Text gilt nur mit denselben Platzhaltern', () => {
    const valid = validOverrides(catalog, {
      de: { 'tickets.count': '{count} Tickets offen', 'tickets.title': 'Tickets', 'gibt.es.nicht': 'x' },
      en: { 'tickets.count': 'Open tickets' }
    });
    expect(valid.de).toEqual({ 'tickets.count': '{count} Tickets offen', 'tickets.title': 'Tickets' });
    expect(valid.en).toEqual({});
    expect(checkOwn('{count} Anliegen', 'Tickets')).toBe('placeholders');
    expect(checkOwn('{count} Anliegen', '{count} Tickets')).toBe('ok');
    expect(checkOwn('x', '  ')).toBe('empty');
  });

  it('{brand} und {oidc} setzt t() selbst - sie dürfen fehlen oder dazukommen', () => {
    expect(checkOwn('Willkommen bei {brand}', 'Willkommen')).toBe('ok');
    expect(checkOwn('Anliegen', 'Anliegen bei {brand}')).toBe('ok');
  });

  it('t() nimmt den eigenen Text vor dem Katalog und fällt nach dem Zurücksetzen zurück', () => {
    const own = validOverrides(catalog, { de: { 'tickets.title': 'Tickets' } });
    expect(translate(catalog, 'de', 'tickets.title', undefined, own)).toBe('Tickets');
    expect(translate(catalog, 'en', 'tickets.title', undefined, own)).toBe('Requests');
    expect(translate(catalog, 'de', 'tickets.title', undefined, validOverrides(catalog, {}))).toBe('Anliegen');
  });

  it('HTML bleibt Text - t() gibt den Text unverändert zurück, nichts wird ausgewertet', () => {
    const own = validOverrides(catalog, { de: { 'tickets.title': '<b>Tickets</b>' } });
    expect(translate(catalog, 'de', 'tickets.title', undefined, own)).toBe('<b>Tickets</b>');
  });
});

describe('Liste und Suche', () => {
  const entries = buildEntries(catalog, owners, { de: { 'crm.title': 'Firmen' } }, (owner) => owner !== 'crm');

  it('zeigt nur Schlüssel des Core und eingeschalteter Module', () => {
    expect(entries.map((e) => e.key)).not.toContain('crm.title');
    expect(entries.map((e) => e.key)).toContain('auth.welcome');
  });

  it('sucht in Schlüssel und Texten beider Sprachen', () => {
    expect(searchEntries(entries, 'REQUESTS').map((e) => e.key)).toEqual(['tickets.count', 'tickets.hint', 'tickets.title']);
    expect(searchEntries(entries, 'auth.').map((e) => e.key)).toEqual(['auth.welcome']);
    const all = buildEntries(catalog, owners, { de: { 'crm.title': 'Firmen' } });
    expect(searchEntries(all, '', true).map((e) => e.key)).toEqual(['crm.title']);
    expect(searchEntries(all, 'firmen').map((e) => e.key)).toEqual(['crm.title']);
  });
});

describe('Ersetzen in allen Texten', () => {
  const entries = buildEntries(catalog, owners, {});

  it('ersetzt ganze Wörter, groß wie klein, nie in Platzhaltern', () => {
    expect(replaceWord('Neue anliegen kommen', 'Anliegen', 'Tickets')).toBe('Neue tickets kommen');
    expect(replaceWord('Anliegensliste', 'Anliegen', 'Tickets')).toBeNull();
    expect(replaceWord('{Anliegen} und Anliegen', 'Anliegen', 'Tickets')).toBe('{Anliegen} und Tickets');
    expect(replaceWord('Organisationen', 'Anliegen', 'Tickets')).toBeNull();
    expect(replaceWord('Über Anliegen.', 'Anliegen', 'Tickets')).toBe('Über Tickets.');
  });

  it('zeigt eine Vorschau aller betroffenen Schlüssel', () => {
    const plan = planReplace(entries, 'de', 'Anliegen', 'Tickets');
    expect(plan).toEqual([
      { key: 'tickets.count', before: '{count} Anliegen offen', after: '{count} Tickets offen' },
      { key: 'tickets.hint', before: 'Neue anliegen kommen per Mail.', after: 'Neue tickets kommen per Mail.' },
      { key: 'tickets.title', before: 'Anliegen', after: 'Tickets' }
    ]);
    expect(countWord(entries, 'de', 'Anliegen')).toBe(3);
    expect(countWord(entries, 'de', 'Projekte')).toBe(0);
  });

  it('übernimmt nur Abgehaktes, und zurück zum Original heisst zurücksetzen', () => {
    const plan = planReplace(entries, 'de', 'Anliegen', 'Tickets').filter((step) => step.key !== 'tickets.hint');
    expect(changesFor(entries, 'de', plan)).toEqual({ 'tickets.count': '{count} Tickets offen', 'tickets.title': 'Tickets' });
    const replaced = buildEntries(catalog, owners, { de: { 'tickets.title': 'Tickets' } });
    const back = planReplace(replaced, 'de', 'Tickets', 'Anliegen');
    expect(changesFor(replaced, 'de', back)).toEqual({ 'tickets.title': null });
  });
});

describe('Anpassungspaket (YAML)', () => {
  it('Rundlauf', () => {
    const overrides = { de: { 'tickets.title': 'Tickets', 'crm.title': 'Firmen' }, en: { 'tickets.title': 'Tickets' } };
    const text = toTermsYaml(overrides);
    expect(text).toContain('tickets.title:');
    const back = parseTermsYaml(text);
    expect(back).toEqual({ ok: true, overrides, count: 3 });
  });

  it('lehnt Kaputtes ab', () => {
    expect(parseTermsYaml('version: 1\nterms: [a]')).toMatchObject({ ok: false, key: 'terms.yaml.noTerms' });
    expect(parseTermsYaml('version: 2\nterms: {}')).toMatchObject({ ok: false, key: 'terms.yaml.version' });
    expect(parseTermsYaml('terms:\n  "a b":\n    de: x')).toMatchObject({ ok: false, key: 'terms.yaml.badEntry' });
    expect(parseTermsYaml('terms:\n  a.b:\n    fr: x')).toMatchObject({ ok: false, key: 'terms.yaml.badEntry' });
    expect(parseTermsYaml('terms: !!js/function x')).toMatchObject({ ok: false });
    expect(parseTermsYaml('terms: {')).toMatchObject({ ok: false, key: 'terms.yaml.syntax' });
  });
});
