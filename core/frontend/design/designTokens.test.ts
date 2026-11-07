import { describe, it, expect } from 'vitest';
import {
  clearColor,
  emptyTheme,
  normalizeTheme,
  hasChanges,
  MEANING_COLORS,
  NEUTRAL_COLORS,
  PRESETS,
  setColor,
  themeToCss,
  type DesignTheme
} from './designTokens';
import { parseOklch } from './color';

/**
 * Das Theme wird zu einem Stylesheet, und das Stylesheet ist das Design.
 *
 * Geht hier etwas schief, gibt es keine Fehlermeldung - es sieht einfach
 * falsch aus, oder gar nicht anders als vorher. Deshalb wird hier geprüft,
 * was tatsächlich herauskommt, nicht nur, dass es nicht wirft.
 */

const success = MEANING_COLORS.find((spec) => spec.token === 'success')!;
const background = NEUTRAL_COLORS.find((spec) => spec.token === 'background')!;
const violett = parseOklch('oklch(0.5417 0.279 292.74)')!;

describe('themeToCss', () => {
  it('erzeugt aus einem leeren Theme nichts', () => {
    expect(themeToCss(emptyTheme())).toBe('');
  });

  it('trennt hell und dunkel, statt beides mit einem Wert zu erschlagen', () => {
    const theme: DesignTheme = {
      base: { radius: '0.9rem' },
      light: { background: '0 0% 98%' },
      dark: { background: '0 0% 7%' },
      css: ''
    };

    const css = themeToCss(theme);

    expect(css).toContain(':root {\n  --radius: 0.9rem;\n}');
    expect(css).toContain('.dark {\n  --background: 0 0% 7%;\n}');
  });

  it('sperrt die hellen Farben gegen den Dunkelmodus ab', () => {
    /*
     * Der Fehler, den diese Zeile verhindert: das Stylesheet des Themes steht
     * hinter `app.css`, und bei gleicher Spezifität gewinnt der spätere
     * Block. Ein schlichtes `:root` für die hellen Farben würde damit auch
     * den `.dark`-Block aus `app.css` schlagen - man stellt den Hintergrund
     * im Hellen auf Weiß und der Dunkelmodus wird ebenfalls weiß.
     */
    const css = themeToCss({ ...emptyTheme(), light: { background: '0 0% 98%' } });

    expect(css).toContain(':root:not(.dark) {');
    expect(css).not.toMatch(/^:root \{/m);
  });

  it('lässt Formen bewusst in beiden Helligkeiten gelten', () => {
    // `--radius` und `--spacing` kennt `app.css` nur in `:root`; sie dürfen
    // und sollen deshalb ungeschützt bleiben.
    const css = themeToCss({ ...emptyTheme(), base: { radius: '0.9rem' } });

    expect(css).toBe(':root {\n  --radius: 0.9rem;\n}');
  });

  it('macht aus der Schriftgröße eine Regel, nicht nur ein Token', () => {
    const css = themeToCss({ ...emptyTheme(), base: { 'font-size-base': '18px' } });

    expect(css).toContain('html {\n  font-size: 18px;\n}');
  });

  it('hängt eigenes CSS ohne Ebene ans Ende', () => {
    // Ohne `@layer` gewinnt es gegen alles, was Tailwind erzeugt - und genau
    // das erwartet man von einem Feld, in das man zum Übersteuern schreibt.
    const css = themeToCss({ ...emptyTheme(), css: '.card { box-shadow: none; }' });

    expect(css).toBe('.card { box-shadow: none; }');
    expect(css).not.toContain('@layer');
  });

  it('lässt leere Werte weg, statt eine kaputte Zeile zu schreiben', () => {
    const css = themeToCss({ ...emptyTheme(), light: { background: '', card: '0 0% 100%' } });

    expect(css).not.toContain('--background');
    expect(css).toContain('--card: 0 0% 100%;');
  });
});

describe('normalizeTheme', () => {
  it('verträgt das leere Objekt, das Django als Vorgabe liefert', () => {
    // Das JSON-Feld hat `default=dict`. `{}` ist in JavaScript wahr, lief
    // also ungeprüft weiter und riss `themeToCss` mit einem
    // `Object.entries(undefined)` um - und damit die Einstellungsseite.
    expect(normalizeTheme({})).toEqual(emptyTheme());
    expect(() => themeToCss(normalizeTheme({}))).not.toThrow();
  });

  it('verträgt null, undefined und Unsinn', () => {
    for (const value of [null, undefined, 42, 'text', []]) {
      expect(normalizeTheme(value)).toEqual(emptyTheme());
    }
  });

  it('füllt fehlende Hälften auf, statt sie zu übernehmen', () => {
    const theme = normalizeTheme({ light: { background: 'oklch(0.9848 0 0)' } });

    expect(theme.light).toEqual({ background: 'oklch(0.9848 0 0)' });
    expect(theme.dark).toEqual({});
    expect(theme.css).toBe('');
  });

  it('wirft weg, was kein Zeichenkettenwert ist', () => {
    const theme = normalizeTheme({ light: { background: 5, card: 'oklch(1 0 0)' } });

    expect(theme.light).toEqual({ card: 'oklch(1 0 0)' });
  });

  /*
   * Designs aus der Zeit vor der Umstellung auf oklch() liegen noch im
   * localStorage und in `UserSettings.theme`. Ein Tripel ohne Farbfunktion
   * wäre heute kein gültiger Wert mehr - es würde nicht auffallen, sondern
   * den Token still auf die Vorgabe zurückfallen lassen.
   */
  it('rechnet ein Design im alten Format beim Einlesen um', () => {
    const theme = normalizeTheme({
      base: { radius: '0.375rem' },
      light: { background: '0 0% 98%' },
      dark: { 'muted-foreground': '0 0% 63%' }
    });

    expect(theme.light.background).toBe('oklch(0.9848 0 0)');
    expect(theme.dark['muted-foreground']).toBe('oklch(0.7079 0 0)');
    // Was keine Farbe ist, geht unverändert durch.
    expect(theme.base.radius).toBe('0.375rem');
  });
});

describe('setColor', () => {
  it('leitet aus einer Bedeutung alle fünf Stufen ab', () => {
    // Sonst stellt man Erfolg auf Violett und die Hinweiskästen bleiben grün.
    const theme = setColor(emptyTheme(), success, 'light', violett);

    expect(Object.keys(theme.light).sort()).toEqual([
      'success',
      'success-border',
      'success-foreground',
      'success-subtle',
      'success-subtle-foreground'
    ]);
    for (const [token, value] of Object.entries(theme.light)) {
      // Alle bunten Stufen tragen denselben Farbton. Die Schrift auf der
      // kräftigen Fläche ist absichtlich unbunt und hat deshalb keinen.
      if (token === 'success-foreground') continue;
      expect(parseOklch(value)!.h).toBeCloseTo(292.74, 2);
    }
  });

  it('zieht den Fokusring mit der Markenfarbe mit', () => {
    const primary = MEANING_COLORS.find((spec) => spec.token === 'primary')!;
    const theme = setColor(emptyTheme(), primary, 'light', violett);

    expect(theme.light.ring).toBe(theme.light.primary);
  });

  it('setzt eine Grundfarbe einzeln, ohne Verwandtschaft', () => {
    const theme = setColor(emptyTheme(), background, 'dark', violett);

    expect(Object.keys(theme.dark)).toEqual(['background']);
  });

  it('rührt die andere Helligkeit nicht an', () => {
    const theme = setColor(emptyTheme(), success, 'light', violett);

    expect(theme.dark).toEqual({});
  });
});

describe('clearColor', () => {
  it('nimmt die ganze Familie zurück, nicht nur die eine Stufe', () => {
    const theme = setColor(emptyTheme(), success, 'light', violett);

    expect(clearColor(theme, success, 'light').light).toEqual({});
  });

  it('verwechselt keine Tokens mit ähnlichem Anfang', () => {
    // `background` darf `background-…` treffen, aber niemals `border`.
    let theme = setColor(emptyTheme(), background, 'light', violett);
    theme = setColor(theme, NEUTRAL_COLORS.find((s) => s.token === 'border')!, 'light', violett);

    expect(Object.keys(clearColor(theme, background, 'light').light)).toEqual(['border']);
  });
});

describe('hasChanges', () => {
  it('erkennt ein unberührtes Design', () => {
    expect(hasChanges(emptyTheme())).toBe(false);
  });

  it('zählt auch reines CSS als Änderung', () => {
    expect(hasChanges({ ...emptyTheme(), css: '.a{}' })).toBe(true);
  });
});

describe('Vorgaben', () => {
  it('lassen sich alle zu gültigem CSS machen', () => {
    for (const preset of PRESETS) {
      const css = themeToCss(preset.theme);
      // Gleich viele öffnende wie schließende Klammern - ein schiefer Block
      // würde den Rest des Stylesheets verschlucken.
      expect((css.match(/{/g) ?? []).length).toBe((css.match(/}/g) ?? []).length);
    }
  });

  it('beginnt mit dem Standard, und der ändert nichts', () => {
    expect(PRESETS[0].id).toBe('standard');
    expect(hasChanges(PRESETS[0].theme)).toBe(false);
  });

  it('gibt jeder Farbe die Schreibweise der Tokens', () => {
    for (const preset of PRESETS) {
      for (const mode of ['light', 'dark'] as const) {
        for (const value of Object.values(preset.theme[mode])) {
          expect(parseOklch(value)).not.toBeNull();
        }
      }
    }
  });
});
