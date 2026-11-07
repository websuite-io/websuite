import { describe, expect, it } from 'vitest';
import { appPath, ownPath, safeHref, safeWebUrl } from './safeHref';

describe('safeHref', () => {
  it('lässt Web, Mail, Telefon und eigene Pfade durch', () => {
    expect(safeHref('https://firma.de/x')).toBe('https://firma.de/x');
    expect(safeHref('http://firma.de')).toBe('http://firma.de/');
    expect(safeHref('mailto:a@b.de')).toBe('mailto:a@b.de');
    expect(safeHref('tel:+49301234')).toBe('tel:+49301234');
    expect(safeHref('/crm/leads/1')).toBe('/crm/leads/1');
  });

  it('nimmt https an, wenn es wie eine Domain aussieht', () => {
    expect(safeHref('firma.de')).toBe('https://firma.de/');
    expect(safeHref('www.linkedin.com/in/anna')).toBe('https://www.linkedin.com/in/anna');
  });

  it('weist Skript und Fremdes ab', () => {
    for (const bad of ['javascript:alert(1)', ' JavaScript:alert(1)', 'java\tscript:alert(1)', 'data:text/html,<script>',
                       'vbscript:x', '//evil.example', 'nur text', '', null, undefined]) {
      expect(safeHref(bad as string)).toBeUndefined();
    }
  });

  it('safeWebUrl nur http(s)', () => {
    expect(safeWebUrl('mailto:a@b.de')).toBeUndefined();
    expect(safeWebUrl('https://nextcloud.example')).toBe('https://nextcloud.example/');
  });
});

describe('Pfad der App (Sicherheits-Review 25.10.2026)', () => {
  // Der Browser macht aus `/\evil.com`, `/\t/evil.com` und `/\n/evil.com` eine fremde Adresse.
  const fremd = ['/\\evil.com', '/\t/evil.com', '/\n/evil.com', '/\r/evil.com', '//evil.com', '/ /evil.com'.replace(' ', '\u0000')];

  it('safeHref nimmt solche Pfade nicht als eigene', () => {
    for (const value of fremd) expect(safeHref(value), JSON.stringify(value)).toBeUndefined();
    expect(safeHref('/crm/lead/1')).toBe('/crm/lead/1');
  });

  it('appPath nimmt nur Pfade dieser Seite', async () => {
    const { appPath } = await import('./safeHref');
    for (const value of fremd) expect(appPath(value), JSON.stringify(value)).toBeUndefined();
    expect(appPath('/kpi/abc?x=1#y')).toBe('/kpi/abc?x=1#y');
    expect(appPath('https://evil.com')).toBeUndefined();
    expect(appPath('kpi')).toBeUndefined();
  });
});

describe('appPath und ownPath', () => {
  it('nur Pfade der App', () => {
    expect(appPath('/crm/leads?x=1')).toBe('/crm/leads?x=1');
    for (const bad of ['//evil.example', '/\\evil.example', '/\t/evil.example', '/\n/evil.example', 'https://x.de', '', null]) {
      expect(appPath(bad)).toBeUndefined();
    }
  });

  it('erkennt Adressen der eigenen Herkunft', () => {
    const origin = 'https://suite.example.org';
    expect(ownPath('https://suite.example.org/crm?x=1#y', origin)).toBe('/crm?x=1#y');
    expect(ownPath('https://cloud.example.org/crm', origin)).toBeUndefined();
    expect(ownPath('http://suite.example.org/crm', origin)).toBeUndefined();
    expect(ownPath('javascript:alert(1)', origin)).toBeUndefined();
  });
});
