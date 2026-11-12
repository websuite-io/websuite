import { describe, it, expect } from 'vitest';
import { readFileSync } from 'node:fs';
import { PRESETS, THEME_STYLE_ID, themeToCss, type DesignTheme } from './designTokens';
import { resolveMode } from '#core/design/theme.ts';
import type { Brightness } from '#core/platform/types.ts';

/**
 * Das Design steht zweimal im Code.
 *
 * Einmal hier als `themeToCss`, und einmal als Handarbeit im Inline-Skript von
 * `app.html` - dort, weil es vor dem ersten Zeichnen laufen muss und deshalb
 * nichts importieren kann. Zwei Fassungen derselben Regel driften, und die
 * Folge wäre die unangenehmste Sorte Fehler: für einen Sekundenbruchteil ein
 * anderes Design als danach.
 *
 * Also wird das Skript hier tatsächlich ausgeführt und sein Ergebnis mit dem
 * der App verglichen.
 */

interface Run {
  /** Das Stylesheet, das eingehängt worden wäre. */
  css: string | null;
  /** Die Klassen, die auf `<html>` gelandet sind. */
  classes: string[];
  dataset: Record<string, string>;
  /** Was direkt auf `<html>` gesetzt wurde - die Farbe fürs erste Zeichnen. */
  style: Record<string, string>;
  /** Die Id, die das Skript dem eingehängten `<style>` gegeben hat. */
  styleId: string;
}

/** Führt das Inline-Skript aus `app.html` aus und gibt zurück, was es getan hätte. */
function run(
  store: Record<string, string | null>,
  options: { search?: string; prefersDark?: boolean } = {}
): Run {
  const html = readFileSync('src/app.html', 'utf-8');
  const code = /<script>([\s\S]*?)<\/script>/.exec(html)?.[1];
  if (!code) throw new Error('Kein Inline-Skript in app.html gefunden.');

  let injected: string | null = null;
  const element = {
    id: '',
    set textContent(value: string) {
      injected = value;
    }
  };

  const classes: string[] = [];
  const dataset = {} as Record<string, string>;
  const style = {} as Record<string, string>;
  const document = {
    documentElement: {
      classList: { add: (name: string) => classes.push(name) },
      dataset,
      style
    },
    createElement: () => element,
    head: { append() {} }
  };
  const localStorage = { getItem: (key: string) => store[key] ?? null };

  new Function('document', 'localStorage', 'location', 'matchMedia', code)(
    document,
    localStorage,
    { search: options.search ?? '' },
    () => ({ matches: options.prefersDark ?? false })
  );

  return { css: injected, classes, dataset, style, styleId: element.id };
}

/** Führt das Skript gegen ein Theme aus und gibt das Stylesheet zurück. */
function bootstrap(theme: DesignTheme | null, search = ''): string | null {
  return run({ 'design-theme': theme ? JSON.stringify(theme) : null }, { search }).css;
}

describe('das Inline-Skript in app.html', () => {
  it('erzeugt dasselbe Stylesheet wie die App', () => {
    for (const preset of PRESETS) {
      const theme = { ...preset.theme, css: '.card { box-shadow: none; }' };
      const expected = themeToCss(theme);
      if (!expected) continue;

      expect(bootstrap(theme), `Vorgabe „${preset.label}"`).toBe(expected);
    }
  });

  it('deckt auch Schriftgröße und Dichte ab', () => {
    const theme: DesignTheme = {
      base: { radius: '0.9rem', spacing: '0.3rem', 'font-size-base': '18px' },
      light: { background: 'oklch(0.9848 0 0)' },
      dark: { background: 'oklch(0.1815 0 0)' },
      css: ''
    };

    expect(bootstrap(theme)).toBe(themeToCss(theme));
  });

  it('benutzt dieselbe Style-Id wie der Store', () => {
    /*
     * Zwei Stellen, die übereinstimmen müssen, und nichts prüfte es.
     *
     * Das Inline-Skript hängt das Stylesheet vor dem ersten Zeichnen ein, der
     * Store greift danach **dasselbe** Element wieder auf
     * (`getElementById(THEME_STYLE_ID)`). Driften die Ids auseinander, legt der
     * Store ein zweites `<style>` an, beide bleiben im Dokument, und welches
     * gewinnt, entscheidet die Reihenfolge - ein Fehler, der nichts meldet und
     * nur manchmal falsch aussieht.
     *
     * Aufgefallen beim Umbenennen von Textflow auf modulstack.app: die Id steht in
     * `app.html` als Literal und lässt sich von dort nicht importieren.
     */
    const theme = { ...PRESETS[1].theme, css: '' };
    expect(run({ 'design-theme': JSON.stringify(theme) }).styleId).toBe(THEME_STYLE_ID);
  });

  it('hängt ohne gespeichertes Design nichts ein', () => {
    expect(bootstrap(null)).toBeNull();
  });

  it('überspringt das Design bei ?design=aus', () => {
    // Der Notausgang: wer sich mit eigenem CSS ausgesperrt hat, kommt darüber
    // wieder an die Einstellungen.
    expect(bootstrap(PRESETS[1].theme, '?design=aus')).toBeNull();
  });

  it('überspringt Werte aus der Zeit vor oklch()', () => {
    // Im localStorage liegt der rohe Stand, nicht der umgerechnete. Ein
    // blosses Tripel ohne Farbfunktion ist heute kein gültiger Wert - lieber
    // für einen Augenblick die Vorgabe als ein dauerhaft kaputter Token.
    const gemischt: DesignTheme = {
      base: { radius: '0.375rem' },
      light: { background: '0 0% 98%', card: 'oklch(1 0 0)' },
      dark: {},
      css: ''
    };

    const css = bootstrap(gemischt)!;
    expect(css).toContain('--card: oklch(1 0 0);');
    expect(css).toContain('--radius: 0.375rem;');
    expect(css).not.toContain('--background');
  });

  it('lässt sich von kaputtem Inhalt nicht aufhalten', () => {
    // Der Rest des Skripts setzt Helligkeit und Akzent - ein Fehler hier darf
    // die Seite nicht ohne Design dastehen lassen.
    expect(() => bootstrap({ base: null, light: 1 } as never)).not.toThrow();
  });
});

/**
 * Die Helligkeit steht - wie das Design - zweimal im Code: hier als
 * `resolveMode`, und als Handarbeit im Inline-Skript. Seit es drei Werte gibt
 * statt zwei, ist das Driften teurer: `system` wäre sonst für einen
 * Sekundenbruchteil hell und danach dunkel.
 */
describe('die Helligkeit im Inline-Skript', () => {
  const faelle: { brightness: Brightness | null; prefersDark: boolean; dark: boolean }[] = [
    { brightness: 'dark', prefersDark: false, dark: true },
    { brightness: 'dark', prefersDark: true, dark: true },
    { brightness: 'light', prefersDark: true, dark: false },
    { brightness: 'light', prefersDark: false, dark: false },
    { brightness: 'system', prefersDark: true, dark: true },
    { brightness: 'system', prefersDark: false, dark: false },
    // Kein gespeicherter Wert heisst dasselbe wie `system` - der erste Besuch
    // ist derselbe Fall wie „folge dem System".
    { brightness: null, prefersDark: true, dark: true },
    { brightness: null, prefersDark: false, dark: false }
  ];

  for (const fall of faelle) {
    const name = fall.brightness ?? 'nichts gespeichert';
    it(`setzt bei ${name} und System=${fall.prefersDark ? 'dunkel' : 'hell'} ${fall.dark ? 'dunkel' : 'hell'}`, () => {
      const result = run({ theme: fall.brightness }, { prefersDark: fall.prefersDark });
      expect(result.classes.includes('dark')).toBe(fall.dark);
    });
  }

  it('kommt zum selben Ergebnis wie resolveMode', () => {
    // `resolveMode` liest `matchMedia` vom echten Fenster; unter `environment:
    // node` gibt es keines, also wird nur der Fall geprüft, in dem die Antwort
    // nicht davon abhängt.
    for (const brightness of ['light', 'dark'] as Brightness[]) {
      const dunkelLautSkript = run({ theme: brightness }).classes.includes('dark');
      expect(dunkelLautSkript).toBe(resolveMode(brightness) === 'dark');
    }
  });

  it('setzt den Akzent als Attribut', () => {
    expect(run({ accent: 'violett' }).dataset.accent).toBe('violett');
  });

  it('setzt kein Akzent-Attribut, wenn keiner gespeichert ist', () => {
    expect(run({}).dataset.accent).toBeUndefined();
  });
});

/**
 * Die Farbe des ersten Zeichnens.
 *
 * Die ausgelieferte Hülle trägt kein Stylesheet mehr - bis das JavaScript
 * läuft, gilt nur, was das Inline-Skript direkt auf `<html>` setzt. Diese Werte
 * stehen dort zwangsläufig literal, und genau deshalb müssen sie hier gegen
 * `app.css` geprüft werden: driften sie, blitzt bei jedem Laden die falsche
 * Farbe auf, und niemand sucht den Fehler in einem Inline-Skript.
 */
describe('die Hintergrundfarbe vor dem Stylesheet', () => {
  const css = readFileSync('core/designs/standard/app.css', 'utf-8');

  function tokenAus(block: string): string {
    const bereich = css.slice(css.indexOf(block));
    return /--background:\s*([^;]+);/.exec(bereich)![1].trim();
  }

  it('setzt im Hellen denselben Wert wie app.css', () => {
    expect(run({ theme: 'light' }).style.backgroundColor).toBe(tokenAus(':root {'));
  });

  it('setzt im Dunkeln denselben Wert wie app.css', () => {
    expect(run({ theme: 'dark' }).style.backgroundColor).toBe(tokenAus('.dark {'));
  });

  it('folgt dem System, wenn nichts eingestellt ist', () => {
    const dunkel = run({}, { prefersDark: true }).style.backgroundColor;
    expect(dunkel).toBe(tokenAus('.dark {'));
  });
});
