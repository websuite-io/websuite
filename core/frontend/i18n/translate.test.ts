import { describe, expect, it } from 'vitest';
import { de } from './de';
import { en } from './en';
import { fill, pickLanguage, resolveLocale, translate, withMessages, withOverrides, type Catalog } from './translate';

const catalog: Catalog = {
  de: { 'a.gruss': 'Hallo {name}', 'a.nur': 'Nur deutsch' },
  en: { 'a.gruss': 'Hello {name}' }
};

describe('translate', () => {
  it('nimmt die Sprache, dann Deutsch, dann den Schlüssel', () => {
    expect(translate(catalog, 'en', 'a.gruss', { name: 'Anna' })).toBe('Hello Anna');
    expect(translate(catalog, 'en', 'a.nur')).toBe('Nur deutsch');
    expect(translate(catalog, 'en', 'a.fehlt')).toBe('a.fehlt');
  });

  it('lässt unbekannte Platzhalter stehen', () => {
    expect(fill('{a} und {b}', { a: 1 })).toBe('1 und {b}');
  });
});

describe('resolveLocale', () => {
  it('folgt der Wahl, sonst dem Browser, sonst Englisch', () => {
    expect(resolveLocale('en', ['de-DE'])).toBe('en');
    expect(resolveLocale('', ['de-AT', 'en'])).toBe('de');
    expect(resolveLocale('', ['fr-FR', 'en-US'])).toBe('en');
    expect(resolveLocale('', ['fr-FR'])).toBe('en');
    expect(resolveLocale('xx', [])).toBe('de');
  });
});

describe('withMessages', () => {
  it('nimmt nur Schlüssel unter der Kennung', () => {
    const next = withMessages(catalog, 'crm', { en: { 'crm.x': 'X' } });
    expect(next.en['crm.x']).toBe('X');
    expect(catalog.en['crm.x']).toBeUndefined();
    expect(() => withMessages(catalog, 'crm', { de: { 'a.gruss': '!' } })).toThrow(/a.gruss/);
  });
});

describe('Texte des Core', () => {
  it('haben in beiden Sprachen dieselben Schlüssel und keine leeren', () => {
    expect(Object.keys(en).sort()).toEqual(Object.keys(de).sort());
    for (const texts of [de, en]) {
      for (const [key, text] of Object.entries(texts)) expect(text, key).not.toBe('');
    }
  });

  it('verwenden in beiden Sprachen dieselben Platzhalter', () => {
    const platzhalter = (text: string) => [...text.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
    for (const key of Object.keys(de) as (keyof typeof de)[]) {
      expect(platzhalter(en[key]), key).toEqual(platzhalter(de[key]));
    }
  });
});

describe('withOverrides', () => {
  const catalog: Catalog = { de: { 'auth.oidc': 'Mit Anmeldedienst anmelden' }, en: { 'auth.oidc': 'Sign in with provider' } };

  it('ersetzt vorhandene Texte, auch die des Core', () => {
    const next = withOverrides(catalog, 'websuite.anmeldung', { de: { 'auth.oidc': 'Mit Libre Workspace anmelden' } });
    expect(translate(next, 'de', 'auth.oidc')).toBe('Mit Libre Workspace anmelden');
    expect(translate(next, 'en', 'auth.oidc')).toBe('Sign in with provider');
  });

  it('lehnt Schlüssel ab, die es nicht gibt - ein Tippfehler fiele sonst still durch', () => {
    expect(() => withOverrides(catalog, 'websuite.anmeldung', { de: { 'auth.odic': 'x' } })).toThrow(/gibt es nicht/);
  });
});

describe('pickLanguage', () => {
  const ext = { label: 'Anrufe', label_en: 'Calls', summary: 'Leads anrufen', summary_en: '' };
  it('nimmt Englisch, wo es das gibt', () => {
    expect(pickLanguage(ext, 'label', 'en')).toBe('Calls');
    expect(pickLanguage(ext, 'label', 'de')).toBe('Anrufe');
  });
  it('fällt auf Deutsch zurück, wenn Englisch fehlt oder leer ist', () => {
    expect(pickLanguage(ext, 'summary', 'en')).toBe('Leads anrufen');
    expect(pickLanguage({ label: 'X' }, 'label', 'en')).toBe('X');
    expect(pickLanguage(null, 'label', 'en')).toBe('');
  });
});
