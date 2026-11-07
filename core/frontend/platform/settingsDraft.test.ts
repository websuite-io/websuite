import { describe, expect, it } from 'vitest';
import { clearColor, COLORS, emptyTheme, setColor } from '#core/design/designTokens.ts';
import {
  asNumber,
  defaultSettings,
  dirtyFields,
  dirtySections,
  equal,
  fromApi,
  isDirty,
  oneOf,
  toApi,
  withDiscarded,
  type ModuleSettingsSpec,
  type Settings
} from './settingsDraft';

/**
 * Ein erfundenes Modul. Die Plattform kennt die Felder keines echten Moduls,
 * also prüft sie ihr Rechnen auch ohne eines - mit zwei Abschnitten, einer Zahl
 * und einer Auswahl, wie ein Modul sie typischerweise mitbringt.
 */
const DEMO: ModuleSettingsSpec = {
  module: 'demo',
  defaults: () => ({ seitengroesse: 25, sortierung: 'neu' }),
  fromApi: (values) => ({
    seitengroesse: asNumber(values.seitengroesse, 25),
    sortierung: oneOf(values.sortierung, ['neu', 'alt'] as const, 'neu')
  }),
  sections: { liste: ['seitengroesse'], ordnung: ['sortierung'] }
};
const SPECS = [DEMO];

function pair(): [Settings, Settings] {
  return [defaultSettings(SPECS), defaultSettings(SPECS)];
}

describe('equal', () => {
  it('hält zwei frische Vorgaben für gleich', () => {
    const [saved, draft] = pair();
    expect(equal(saved, draft)).toBe(true);
  });

  it('sieht über vertauschte Schlüsselreihenfolge hinweg', () => {
    // Der Grund, warum `JSON.stringify` hier nicht reicht: `setColor` und
    // `clearColor` fügen Token in beliebiger Reihenfolge ein und löschen sie
    // wieder, zwei inhaltlich gleiche Designs hätten also verschiedene
    // Schlüsselreihenfolgen - und der Speichern-Knopf stünde auf „geändert".
    const a = { base: { radius: '1rem', 'font-sans': 'serif' }, light: {}, dark: {}, css: '' };
    const b = { base: { 'font-sans': 'serif', radius: '1rem' }, light: {}, dark: {}, css: '' };

    expect(JSON.stringify(a)).not.toBe(JSON.stringify(b));
    expect(equal(a, b)).toBe(true);
  });

  it('merkt einen Unterschied in der Tiefe', () => {
    const a = { base: { radius: '1rem' }, light: {}, dark: {}, css: '' };
    const b = { base: { radius: '2rem' }, light: {}, dark: {}, css: '' };
    expect(equal(a, b)).toBe(false);
  });

  it('merkt ein zusätzliches Feld', () => {
    expect(equal({ a: 1 }, { a: 1, b: 2 })).toBe(false);
    expect(equal({ a: 1, b: 2 }, { a: 1 })).toBe(false);
  });

  it('vergleicht Listen der Länge und der Stelle nach', () => {
    expect(equal([1, 2, 3], [1, 2, 3])).toBe(true);
    expect(equal([1, 2, 3], [3, 2, 1])).toBe(false);
    expect(equal([1, 2], [1, 2, 3])).toBe(false);
    expect(equal([1], { 0: 1 })).toBe(false);
  });

  it('unterscheidet null von einem Objekt', () => {
    expect(equal(null, {})).toBe(false);
    expect(equal(null, null)).toBe(true);
  });
});

describe('dirtyFields', () => {
  it('ist leer, solange nichts geändert ist', () => {
    const [saved, draft] = pair();
    expect([...dirtyFields(saved, draft, SPECS)]).toEqual([]);
  });

  it('nennt genau das geänderte Feld, mit seinem Besitzer', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'orange';
    expect([...dirtyFields(saved, draft, SPECS)]).toEqual(['platform.accent']);

    draft.platform.accent = saved.platform.accent;
    draft.modules.demo.sortierung = 'alt';
    expect([...dirtyFields(saved, draft, SPECS)]).toEqual(['demo.sortierung']);
  });

  it('wird wieder leer, wenn ein Wert hin- und zurückgestellt wird', () => {
    // Das ist der Grund für den Vergleich statt eines `changed`-Flags: ein Flag
    // bliebe hier stehen.
    const [saved, draft] = pair();
    draft.modules.demo.seitengroesse = 50;
    expect(dirtyFields(saved, draft, SPECS).size).toBe(1);

    draft.modules.demo.seitengroesse = saved.modules.demo.seitengroesse;
    expect(dirtyFields(saved, draft, SPECS).size).toBe(0);
  });

  it('bemerkt eine Designänderung, die tief im Objekt steckt', () => {
    const [saved, draft] = pair();
    draft.platform.theme = setColor(emptyTheme(), COLORS[0], 'light', { l: 0.5, c: 0.1, h: 40 });

    expect([...dirtyFields(saved, draft, SPECS)]).toEqual(['platform.theme']);
  });

  it('meldet ein gesetztes und wieder gelöschtes Token nicht als Änderung', () => {
    const [saved, draft] = pair();
    const spec = COLORS[0];
    const touched = setColor(emptyTheme(), spec, 'light', { l: 0.5, c: 0.1, h: 40 });
    draft.platform.theme = clearColor(touched, spec, 'light');

    expect(isDirty(saved, draft, SPECS, 'design')).toBe(false);
  });

  it('sieht nur die angemeldeten Module', () => {
    // Ein Modul, das dieses Produkt nicht nennt, hat auf der Seite nichts zu
    // suchen - auch nicht im Zähler am Knopf.
    const [saved, draft] = pair();
    draft.modules.fremd = { irgendwas: 1 };
    expect(dirtyFields(saved, draft, SPECS).size).toBe(0);
  });
});

describe('isDirty', () => {
  it('trennt die Abschnitte - auch über Besitzer hinweg', () => {
    const [saved, draft] = pair();
    draft.modules.demo.sortierung = 'alt';

    expect(isDirty(saved, draft, SPECS)).toBe(true);
    expect(isDirty(saved, draft, SPECS, 'demo.ordnung')).toBe(true);
    expect(isDirty(saved, draft, SPECS, 'demo.liste')).toBe(false);
    expect(isDirty(saved, draft, SPECS, 'design')).toBe(false);
  });

  it('zählt die offenen Abschnitte', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'rose';
    draft.modules.demo.seitengroesse = 100;

    expect(dirtySections(saved, draft, SPECS)).toEqual(['accent', 'demo.liste']);
  });

  it('hält eine umgeschaltete Helligkeit für eine Änderung', () => {
    // `brightness` ist eine Einstellung. Dass `mode` - hell oder dunkel, wie es
    // gerade aussieht - *keine* ist, steckt darin, dass es in
    // `PlatformSettings` gar nicht vorkommt.
    const [saved, draft] = pair();
    draft.platform.brightness = 'dark';
    expect(isDirty(saved, draft, SPECS, 'brightness')).toBe(true);
  });

  it('kennt einen unbekannten Abschnitt nicht als offen', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'rose';
    expect(isDirty(saved, draft, SPECS, 'gibt.esnicht')).toBe(false);
  });
});

describe('withDiscarded', () => {
  it('holt nur den genannten Abschnitt zurück', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'gruen';
    draft.modules.demo.seitengroesse = 75;

    const next = withDiscarded(saved, draft, SPECS, 'accent');

    expect(next.platform.accent).toBe(saved.platform.accent);
    expect(next.modules.demo.seitengroesse).toBe(75);
  });

  it('holt einen Modulabschnitt zurück, ohne die Plattform anzufassen', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'gruen';
    draft.modules.demo.sortierung = 'alt';

    const next = withDiscarded(saved, draft, SPECS, 'demo.ordnung');

    expect(next.modules.demo.sortierung).toBe('neu');
    expect(next.platform.accent).toBe('gruen');
  });

  it('holt ohne Abschnitt alles zurück', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'gruen';
    draft.platform.brightness = 'dark';
    draft.modules.demo.sortierung = 'alt';

    expect(isDirty(saved, withDiscarded(saved, draft, SPECS), SPECS)).toBe(false);
  });

  it('lässt den Entwurf unverändert und gibt eine Kopie zurück', () => {
    const [saved, draft] = pair();
    draft.platform.accent = 'gruen';

    withDiscarded(saved, draft, SPECS, 'accent');

    expect(draft.platform.accent).toBe('gruen');
  });

  it('teilt kein Objekt mit dem gesicherten Stand', () => {
    // Sonst machte die nächste Änderung am Entwurf den Vergleich blind: beide
    // Seiten zeigten auf dasselbe Design und wären immer gleich.
    const [saved, draft] = pair();
    draft.platform.theme = setColor(emptyTheme(), COLORS[0], 'light', { l: 0.5, c: 0.1, h: 40 });

    const next = withDiscarded(saved, draft, SPECS, 'design');
    expect(next.platform.theme).not.toBe(saved.platform.theme);

    next.platform.theme.base['radius'] = '9rem';
    expect(saved.platform.theme.base['radius']).toBeUndefined();
    expect(isDirty(saved, next, SPECS, 'design')).toBe(true);
  });
});

describe('fromApi', () => {
  it('nimmt die Vorgaben, wenn nichts da ist', () => {
    expect(fromApi(null, SPECS)).toEqual(defaultSettings(SPECS));
  });

  it('liest die Plattform und jedes angemeldete Modul', () => {
    const settings = fromApi(
      {
        platform: { brightness: 'dark', accent: 'violett', theme: { base: { radius: '1rem' } } },
        modules: { demo: { seitengroesse: 50, sortierung: 'alt' } }
      },
      SPECS
    );

    expect(settings.platform.brightness).toBe('dark');
    expect(settings.platform.accent).toBe('violett');
    expect(settings.platform.theme.base['radius']).toBe('1rem');
    expect(settings.modules.demo).toEqual({ seitengroesse: 50, sortierung: 'alt' });
  });

  it('fällt auf die Vorgaben zurück, wenn das Modul noch nie gespeichert hat', () => {
    // Genau der Fall nach einer neuen Installation: die Plattformzeile steht,
    // die Modulzeile gibt es noch nicht.
    const settings = fromApi({ platform: { brightness: 'light' }, modules: {} }, SPECS);

    expect(settings.platform.brightness).toBe('light');
    expect(settings.modules.demo).toEqual(DEMO.defaults());
  });

  it('übergeht die Einstellungen eines Moduls, das nicht angemeldet ist', () => {
    const settings = fromApi({ platform: {}, modules: { crm: { seitengroesse: 99 } } }, SPECS);

    expect(Object.keys(settings.modules)).toEqual(['demo']);
  });

  it('weist eine unbekannte Helligkeit ab statt sie durchzulassen', () => {
    const settings = fromApi({ platform: { brightness: 'schummrig' } }, SPECS);
    expect(settings.platform.brightness).toBe('system');
  });

  it('überlässt die Prüfung der Modulwerte dem Modul', () => {
    const settings = fromApi({ modules: { demo: { sortierung: 'zufall' } } }, SPECS);
    expect(settings.modules.demo.sortierung).toBe('neu');
  });
});

describe('toApi', () => {
  it('trennt nach Besitzer', () => {
    const payload = toApi(defaultSettings(SPECS), SPECS);

    expect(Object.keys(payload.platform!).sort()).toEqual(['accent', 'brightness', 'language', 'theme']);
    expect(Object.keys(payload.modules!.demo).sort()).toEqual(['seitengroesse', 'sortierung']);
  });

  it('schickt nur die angemeldeten Module mit', () => {
    // Der Grund für eine Zeile je Modul: wer nur seine eigenen sendet, kann die
    // anderen gar nicht löschen.
    const settings = defaultSettings(SPECS);
    settings.modules.fremd = { geheim: 1 };
    expect(Object.keys(toApi(settings, SPECS).modules!)).toEqual(['demo']);
  });

  it('kommt ohne Module mit der Plattform allein aus', () => {
    // Ein Produkt ohne ein einziges Modul mit Einstellungen.
    expect(toApi(defaultSettings()).modules).toEqual({});
  });

  it('kommt durch fromApi unverändert zurück', () => {
    const settings = defaultSettings(SPECS);
    settings.platform.accent = 'rose';
    settings.platform.brightness = 'light';
    settings.platform.theme = setColor(emptyTheme(), COLORS[0], 'dark', { l: 0.3, c: 0.05, h: 250 });
    settings.modules.demo.seitengroesse = 40;

    expect(fromApi(toApi(settings, SPECS), SPECS)).toEqual(settings);
  });
});
