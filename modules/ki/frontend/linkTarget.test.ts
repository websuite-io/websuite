import { describe, expect, it } from 'vitest';
import { linkTarget } from './linkTarget';

describe('Ziel eines Links der KI', () => {
  it('zeigt den Host, wie der Browser ihn auflöst', () => {
    expect(linkTarget('https://firma.de/rechnung?id=1')).toBe('firma.de');
    expect(linkTarget('https://Firma.DE:8443/x')).toBe('firma.de:8443');
  });

  it('lässt sich nicht von einem Namen vor @ täuschen', () => {
    expect(linkTarget('https://bank.de@evil.example/login')).toBe('evil.example');
  });

  it('zeigt ähnlich aussehende Zeichen als Punycode', () => {
    expect(linkTarget('https://bаnk.de/')).toBe('xn--bnk-6cd.de'); // kyrillisches а
  });

  it('zeigt bei Mail und Telefon die Adresse, bei Pfaden der App den Pfad', () => {
    expect(linkTarget('mailto:info%40firma.de?subject=x')).toBe('info@firma.de');
    expect(linkTarget('tel:+4930123')).toBe('+4930123');
    expect(linkTarget('/crm/lead/1?x=geheim')).toBe('/crm/lead/1');
    expect(linkTarget('/' + 'a'.repeat(100)).length).toBe(60);
  });
});
