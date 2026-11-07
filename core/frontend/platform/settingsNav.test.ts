import { describe, expect, it } from 'vitest';
import { de, en } from '#core/i18n/messages/settings.ts';
import { LEGACY, SETTINGS_AREAS, resolveSettings, searchSettings, settingsHref, visibleAreas, type SettingsContext } from './settingsNav.ts';

const admin: SettingsContext = { staff: true };
const user: SettingsContext = { staff: false };
const at = (query: string, ctx = admin) => resolveSettings(new URLSearchParams(query), ctx);
const where = (query: string, ctx = admin) => {
  const found = at(query, ctx);
  return `${found.area.id}/${found.sub?.id ?? ''}`;
};

describe('Einstellungen: Aufbau', () => {
  it('jeder Name, jede Zeile und jedes Suchwort steht in beiden Sprachen', () => {
    for (const area of SETTINGS_AREAS) {
      expect(de[area.labelKey]).toBeTruthy();
      for (const key of area.keywordsKeys ?? []) expect(key.endsWith('.keywords') && de[key] && en[key]).toBeTruthy();
      for (const sub of area.subs) {
        for (const key of [sub.labelKey, sub.lineKey, ...sub.keywordsKeys]) expect(de[key] && en[key]).toBeTruthy();
        for (const key of sub.keywordsKeys) expect(key.endsWith('.keywords')).toBe(true);
      }
    }
  });

  it('Organisation und Anpassen nur für Administratoren', () => {
    expect(visibleAreas(admin).map((a) => a.id)).toEqual(['konto', 'organisation', 'anpassen', 'daten', 'verbindungen', 'module', 'ueber']);
    expect(visibleAreas(user).map((a) => a.id)).toEqual(['konto', 'daten', 'verbindungen', 'module', 'ueber']);
  });
});

describe('Einstellungen: Adressen', () => {
  it('ohne Angabe: Mein Konto, ohne Umleitung', () => {
    expect(where('')).toBe('konto/');
    expect(at('').redirect).toBeNull();
  });

  it('gültige Adressen bleiben, wie sie sind', () => {
    expect(where('tab=anpassen&bereich=tabellen')).toBe('anpassen/tabellen');
    expect(at('tab=anpassen&bereich=tabellen&tabelle=t_autos').redirect).toBeNull();
    expect(where('tab=organisation')).toBe('organisation/');
    expect(at('tab=organisation').redirect).toBeNull();
  });

  it.each([
    ['darstellung', 'konto', 'darstellung'],
    ['geraete', 'konto', 'darstellung'],
    ['gruppen', 'organisation', 'gruppen'],
    ['unternehmen', 'organisation', 'unternehmen'],
    ['zusatzfelder', 'anpassen', 'tabellen'],
    ['eigene-tabellen', 'anpassen', 'tabellen'],
    ['begriffe', 'anpassen', 'begriffe'],
    ['schnittstellen', 'verbindungen', 'api'],
    ['apps', 'module', null],
    ['info', 'ueber', null],
    ['lizenzen', 'ueber', null],
    ['fehlermeldungen', 'ueber', null]
  ])('alte Adresse ?tab=%s führt nach %s/%s', (old, tab, bereich) => {
    const found = at(`tab=${old}`);
    expect(found.area.id).toBe(tab);
    expect(found.sub?.id ?? null).toBe(bereich);
    expect(found.redirect).toBe(settingsHref(tab, bereich));
  });

  it('alte Hauptpunkte mit gleichem Namen öffnen die Übersicht', () => {
    for (const old of ['konto', 'daten', 'verbindungen', 'module', 'ueber']) {
      expect(at(`tab=${old}`).area.id).toBe(old);
      expect(at(`tab=${old}`).redirect).toBeNull();
    }
  });

  it('jede alte Adresse hat ein Ziel, das es gibt', () => {
    for (const [old, target] of Object.entries(LEGACY)) {
      const area = SETTINGS_AREAS.find((a) => a.id === target.tab);
      expect(area, old).toBeTruthy();
      if (target.bereich) expect(area!.subs.some((s) => s.id === target.bereich), old).toBe(true);
    }
  });

  it('weitere Angaben gehen mit: die Felder einer eigenen Tabelle', () => {
    expect(at('tab=eigene-tabellen&tabelle=t_autos').redirect).toBe('/settings?tab=anpassen&bereich=tabellen&tabelle=t_autos');
  });

  it('andere Namen einer Unterseite', () => {
    expect(at('tab=daten&bereich=export').redirect).toBe(settingsHref('daten', 'sicherung'));
    expect(where('tab=verbindungen&bereich=mcp')).toBe('verbindungen/api');
  });

  it('Unbekanntes: Hauptpunkt bzw. Mein Konto', () => {
    expect(at('tab=gibtsnicht').redirect).toBe(settingsHref('konto'));
    expect(at('tab=daten&bereich=gibtsnicht').redirect).toBe(settingsHref('daten'));
  });

  it('Admin-Seiten führen andere zu Mein Konto', () => {
    expect(where('tab=organisation&bereich=gruppen', user)).toBe('konto/');
    expect(where('tab=zusatzfelder', user)).toBe('konto/');
  });

  it('nur eine Unterseite: sie steht gleich da', () => {
    // Ohne Admin bleibt unter Verbindungen nur „API und MCP“.
    const found = at('tab=verbindungen', user);
    expect(found.single).toBe(true);
    expect(found.sub?.id).toBe('api');
    expect(found.redirect).toBeNull();
    expect(at('tab=verbindungen&bereich=api', user).redirect).toBeNull();
    // Ohne Passwort (Anmeldung über OIDC) fehlt die Unterseite.
    expect(where('tab=konto&bereich=passwort', { staff: false, hidden: ['konto/passwort'] })).toBe('konto/');
  });
});

describe('Einstellungen: Suche', () => {
  const ids = (query: string, ctx = admin) => searchSettings(query, ctx).map((hit) => `${hit.area.id}/${hit.sub?.id ?? ''}`);

  it('findet Unterseiten über Suchwörter beider Sprachen und springt hinein', () => {
    expect(ids('backup')).toContain('daten/sicherung');
    expect(ids('Zusatzfeld')).toEqual(['anpassen/tabellen']);
    expect(ids('webhook')).toEqual(['verbindungen/webhooks']);
    expect(ids('mikrofon')).toEqual(['konto/darstellung']);
    expect(ids('logo')).toContain('anpassen/marke');
    expect(searchSettings('passwort', admin)[0].href).toBe('/settings?tab=konto&bereich=passwort');
  });

  it('findet Hauptpunkte über ihren Namen', () => {
    expect(ids('organisation')).toContain('organisation/');
    expect(ids('lizenz')).toEqual(['ueber/']);
  });

  it('zeigt Admin-Seiten nur Administratoren', () => {
    expect(ids('zusatzfeld', user)).toEqual([]);
    expect(ids('gruppe', user)).toEqual([]);
  });

  it('leer: keine Treffer', () => {
    expect(searchSettings('  ', admin)).toEqual([]);
  });
});
