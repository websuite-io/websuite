import { deriveFamily, formatOklch, parseOklch, type Oklch } from './color';
import type { Mode } from '#core/platform/types.ts';

/**
 * Die Id des `<style>`, in dem das Design steht.
 *
 * Steht hier und nicht in `core/frontend/design/designTheme.svelte.ts`, obwohl nur der Store
 * sie benutzt: **zwei Stellen müssen sich auf sie einigen** - der Store, der das
 * Element wieder aufgreift, und das Inline-Skript in `app.html`, das es vor dem
 * ersten Zeichnen anlegt. Das Skript kann nichts importieren, also bleibt dort
 * ein Literal; prüfen kann man die Übereinstimmung nur, wenn die andere Seite
 * aus einem gewöhnlichen `.ts` kommt. Ein `$state`-Modul lässt sich unter
 * `environment: 'node'` nicht übersetzen, und damit wäre der Test unmöglich.
 *
 * `designBootstrap.test.ts` hält die beiden zusammen.
 */
export const THEME_STYLE_ID = 'modulstack-design';

/**
 * Die Tokens, aus denen das Design besteht - und was man mit ihnen machen darf.
 *
 * Bewusst ohne Zustand und ohne DOM: was hier steht, ist rechenbar und damit
 * prüfbar. Das Einhängen ins Dokument und das Merken macht
 * `core/frontend/design/designTheme.svelte.ts`.
 *
 * `app.css` meldet jeden Wert über `@theme inline` an, die Tailwind-Klassen
 * zeigen also auf `var(--…)`. Genau deshalb reicht es, die Variablen zur
 * Laufzeit neu zu setzen - kein Neubau, kein Neuladen, und es wirkt überall
 * dort, wo die Oberfläche Tokens benutzt statt fester Farben.
 *
 * Gesetzt wird über ein eingehängtes `<style>`, nicht über `style.setProperty`
 * auf `<html>`: ein Inline-Stil kennt den Unterschied zwischen hell und dunkel
 * nicht und würde beide Helligkeiten mit demselben Wert überschreiben. Ein
 * Stylesheet kann `:root` und `.dark` getrennt bedienen, so wie `app.css` es
 * auch tut.
 */

// `Mode` gehoert der Plattform: das Design ist nur einer von mehreren Lesern.
// Vorher stand der Typ hier *und* in `types.ts` - zwei Definitionen desselben
// Begriffs, die niemand synchron halten musste, weil sie zufaellig gleich waren.
export type { Mode } from '#core/platform/types.ts';

/** Token-Name ohne `--` → Wert, so wie er in `app.css` stünde. */
export type Tokens = Record<string, string>;

export interface DesignTheme {
  /** Gilt für beide Helligkeiten: Radius, Schrift, Dichte. */
  base: Tokens;
  light: Tokens;
  dark: Tokens;
  /** Beliebiges CSS, das zusätzlich eingespielt wird. */
  css: string;
}

export function emptyTheme(): DesignTheme {
  return { base: {}, light: {}, dark: {}, css: '' };
}

/**
 * Macht aus allem, was hereinkommt, ein vollständiges Theme.
 *
 * Nötig, weil von zwei Seiten Unvollständiges kommt: Django liefert für sein
 * JSON-Feld die Vorgabe `{}`, und im localStorage kann ein Stand von einer
 * älteren Fassung liegen. Beides ist in JavaScript wahr, und ohne diese
 * Funktion lief das direkt in ein `Object.entries(undefined)`.
 */
/**
 * Ein gespeicherter Wert aus der Zeit vor der Umstellung auf oklch().
 *
 * Damals stand im Token ein blosses Tripel (`0 0% 98%`) und die Farbfunktion
 * in `@theme inline`. Heute gehört sie in den Wert, ein Tripel allein wäre
 * also kein gültiger Farbwert mehr. Statt solche Designs verfallen zu lassen,
 * werden sie beim Einlesen umgerechnet - einmal, und danach steht die neue
 * Form auch wieder im Speicher.
 *
 * Alles, was keine Farbe ist - `0.375rem`, `15px` -, geht unverändert durch.
 */
function migrateValue(value: string): string {
  if (!/^-?[\d.]+(?:deg)?\s+-?[\d.]+%\s+-?[\d.]+%$/.test(value.trim())) return value;
  const color = parseOklch(value);
  return color ? formatOklch(color) : value;
}

export function normalizeTheme(value: unknown): DesignTheme {
  const source = (value ?? {}) as Partial<DesignTheme>;
  const tokens = (input: unknown): Tokens => {
    if (!input || typeof input !== 'object' || Array.isArray(input)) return {};
    const out: Tokens = {};
    for (const [key, item] of Object.entries(input as Record<string, unknown>)) {
      if (typeof item === 'string') out[key] = migrateValue(item);
    }
    return out;
  };

  return {
    base: tokens(source.base),
    light: tokens(source.light),
    dark: tokens(source.dark),
    css: typeof source.css === 'string' ? source.css : ''
  };
}

/* ------------------------------------------------------------- Katalog --- */

export interface ColorSpec {
  token: string;
  label: string;
  /** Schlüssel für `t()` - angezeigt wird der, `label` ist der deutsche Name. */
  labelKey: string;
  hint?: string;
  hintKey?: string;
  /** Eine Bedeutung mit fünf Stufen - die anderen vier werden abgeleitet. */
  family?: boolean;
}

/** Die Flächen und Schriften, aus denen alles besteht. */
export const NEUTRAL_COLORS: ColorSpec[] = [
  { token: 'background', label: 'Hintergrund', labelKey: 'design.token.background' },
  { token: 'foreground', label: 'Schrift', labelKey: 'design.token.foreground' },
  { token: 'card', label: 'Karten', labelKey: 'design.token.card' },
  { token: 'muted-foreground', label: 'Gedämpfte Schrift', labelKey: 'design.token.mutedForeground' },
  { token: 'border', label: 'Rahmen', labelKey: 'design.token.border' }
];

/** Die Bedeutungen. Je Eintrag fünf Tokens, aus einer Farbe abgeleitet. */
export const MEANING_COLORS: ColorSpec[] = [
  {
    token: 'primary',
    label: 'Markenfarbe',
    labelKey: 'design.token.primary',
    hint: 'übersteuert die Akzentfarbe',
    hintKey: 'design.token.primary.hint',
    family: true
  },
  { token: 'success', label: 'Erfolg', labelKey: 'design.token.success', family: true },
  { token: 'warning', label: 'Warnung', labelKey: 'design.token.warning', family: true },
  { token: 'info', label: 'Information', labelKey: 'design.token.info', family: true },
  { token: 'destructive', label: 'Fehler', labelKey: 'design.token.destructive', family: true },
  {
    token: 'award',
    label: 'Auszeichnung',
    labelKey: 'design.token.award',
    hint: 'Meisterung',
    hintKey: 'design.token.award.hint',
    family: true
  }
];

export const COLORS = [...NEUTRAL_COLORS, ...MEANING_COLORS];

export interface ShapeSpec {
  token: string;
  label: string;
  labelKey: string;
  hint: string;
  hintKey: string;
  min: number;
  max: number;
  step: number;
  unit: string;
  fallback: number;
}

/** Was keine Farbe ist: Rundung, Dichte, Schriftgröße. */
export const SHAPES: ShapeSpec[] = [
  {
    token: 'radius',
    label: 'Eckenradius',
    labelKey: 'design.shape.radius',
    hint: 'Karten, Knöpfe, Felder',
    hintKey: 'design.shape.radius.hint',
    min: 0,
    max: 1.5,
    step: 0.05,
    unit: 'rem',
    fallback: 0.5
  },
  {
    // Tailwind rechnet jeden Abstand als `calc(var(--spacing) * n)`. Ein Wert
    // hier zieht Innenabstände, Lücken und Ränder gleichmäßig mit.
    token: 'spacing',
    label: 'Dichte',
    labelKey: 'design.shape.spacing',
    hint: 'enger oder luftiger',
    hintKey: 'design.shape.spacing.hint',
    min: 0.18,
    max: 0.34,
    step: 0.01,
    unit: 'rem',
    fallback: 0.25
  },
  {
    token: 'font-size-base',
    label: 'Schriftgröße',
    labelKey: 'design.shape.fontSize',
    hint: 'Grundgröße der ganzen App',
    hintKey: 'design.shape.fontSize.hint',
    min: 13,
    max: 20,
    step: 0.5,
    unit: 'px',
    fallback: 16
  },
  {
    // Nur mit „Flächen leicht durchsichtig“ (Einstellungen → Darstellung): wie viel der
    // Kartenfarbe bleibt - `app.css` mischt `--card` mit Durchsicht.
    token: 'surface-opacity',
    label: 'Deckkraft der Flächen',
    labelKey: 'design.shape.surfaceOpacity',
    hint: 'bei „leicht durchsichtig“',
    hintKey: 'design.shape.surfaceOpacity.hint',
    min: 40,
    max: 100,
    step: 2,
    unit: '%',
    fallback: 72
  }
];

export interface FontOption {
  id: string;
  label: string;
  labelKey: string;
  stack: string;
}

export const FONTS: FontOption[] = [
  {
    id: 'system',
    label: 'System',
    labelKey: 'design.fontOption.system',
    stack:
      '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
  },
  {
    id: 'humanist',
    label: 'Humanistisch',
    labelKey: 'design.fontOption.humanist',
    stack: '"Optima", "Segoe UI", Candara, sans-serif'
  },
  {
    id: 'grotesk',
    label: 'Grotesk',
    labelKey: 'design.fontOption.grotesk',
    stack: '"Helvetica Neue", Helvetica, Arial, sans-serif'
  },
  {
    id: 'serif',
    label: 'Serifen',
    labelKey: 'design.fontOption.serif',
    stack: 'Georgia, "Times New Roman", serif'
  },
  {
    id: 'mono',
    label: 'Monospace',
    labelKey: 'design.fontOption.mono',
    stack: 'ui-monospace, "SF Mono", Menlo, Consolas, monospace'
  },
  /*
   * Die einzige Schrift, die nicht vom Betriebssystem kommt, sondern
   * mitgeliefert wird - und die einzige, die nicht nach Geschmack gewählt
   * wird: OpenDyslexic beschwert die Unterlängen, damit Buchstaben sich
   * nicht mehr ineinander drehen. Deshalb steht sie unten und nicht
   * zwischen den Stilrichtungen.
   */
  {
    id: 'dyslexic',
    label: 'OpenDyslexic',
    labelKey: 'design.fontOption.dyslexic',
    stack: '"OpenDyslexic", Verdana, Tahoma, sans-serif'
  }
];

/* ------------------------------------------------------------- Vorgaben --- */

export interface Preset {
  id: string;
  label: string;
  labelKey: string;
  hint: string;
  hintKey: string;
  theme: DesignTheme;
}

/**
 * Fertige Ausgangspunkte.
 *
 * Nicht als Ersatz für die Regler gedacht, sondern als Startpunkt: „Ruhig"
 * einmal antippen und dann die eine Farbe ändern, die stört, ist der Weg, den
 * die meisten nehmen.
 */
export const PRESETS: Preset[] = [
  {
    id: 'standard',
    label: 'Standard',
    labelKey: 'design.presetOption.standard',
    hint: 'wie ausgeliefert',
    hintKey: 'design.presetOption.standard.hint',
    theme: emptyTheme()
  },
  {
    // Nach dem Vorbild der Creative-Cloud-Oberfläche: fast schwarze Fläche,
    // Karten nur wenig heller, Farbe nur dort, wo sie etwas bedeutet.
    id: 'ruhig',
    label: 'Ruhig',
    labelKey: 'design.presetOption.calm',
    hint: 'zurückhaltend, wenig Farbe',
    hintKey: 'design.presetOption.calm.hint',
    theme: {
      base: { radius: '0.375rem' },
      light: {
        background: 'oklch(0.9848 0 0)',
        card: 'oklch(1 0 0)',
        border: 'oklch(0.9157 0 0)',
        'muted-foreground': 'oklch(0.5281 0 0)'
      },
      dark: {
        background: 'oklch(0.1815 0 0)',
        card: 'oklch(0.2267 0 0)',
        popover: 'oklch(0.2267 0 0)',
        border: 'oklch(0.3008 0 0)',
        secondary: 'oklch(0.2697 0 0)',
        muted: 'oklch(0.2697 0 0)',
        'muted-foreground': 'oklch(0.7079 0 0)'
      },
      css: ''
    }
  },
  {
    id: 'weich',
    label: 'Weich',
    labelKey: 'design.presetOption.soft',
    hint: 'runde Ecken, luftig',
    hintKey: 'design.presetOption.soft.hint',
    theme: { base: { radius: '0.9rem', spacing: '0.29rem' }, light: {}, dark: {}, css: '' }
  },
  {
    id: 'kompakt',
    label: 'Kompakt',
    labelKey: 'design.presetOption.compact',
    hint: 'eckig, dicht, mehr auf den Schirm',
    hintKey: 'design.presetOption.compact.hint',
    theme: {
      base: { radius: '0.2rem', spacing: '0.2rem', 'font-size-base': '15px' },
      light: {},
      dark: {},
      css: ''
    }
  }
];

/* ----------------------------------------------------------- Stylesheet --- */

function block(selector: string, tokens: Tokens | undefined): string {
  const lines = Object.entries(tokens ?? {})
    .filter(([, value]) => value !== '' && value != null)
    .map(([token, value]) => `  --${token}: ${value};`);
  return lines.length > 0 ? `${selector} {\n${lines.join('\n')}\n}` : '';
}

/**
 * Das Theme als Stylesheet.
 *
 * Das freie CSS kommt ohne `@layer` ans Ende. Tailwind legt alles, was es
 * erzeugt, in Ebenen - und unbeschichtetes CSS gewinnt gegen jede davon. Das
 * ist genau die Erwartung an ein Feld, in das man schreibt, um etwas zu
 * übersteuern; in eine eigene Ebene gelegt verlöre es gegen die Utilities.
 */
export function themeToCss(theme: DesignTheme): string {
  /*
   * Drei Blöcke mit drei verschiedenen Selektoren, und der mittlere ist der
   * heikle.
   *
   * `base` gilt für beide Helligkeiten und steht deshalb in einem schlichten
   * `:root`. Die hellen Farben dürfen das NICHT - sie stehen in diesem
   * Stylesheet hinter dem `.dark`-Block aus `app.css`, und bei gleicher
   * Spezifität gewinnt der spätere. Ein schlichtes `:root` würde also eine im
   * Hellen gewählte Farbe auch im Dunkeln durchdrücken. `:root:not(.dark)`
   * schließt das aus und wiegt zugleich schwerer als die Vorgabe.
   */
  const parts = [
    block(':root', theme.base),
    block(':root:not(.dark)', theme.light),
    block('.dark', theme.dark)
  ].filter(Boolean);

  const size = theme.base?.['font-size-base'];
  if (size) parts.push(`html {\n  font-size: ${size};\n}`);
  if (theme.css?.trim()) parts.push(theme.css.trim());

  return parts.join('\n\n');
}

/** Als Block zum Einsetzen in `app.css` - für ein Design, das bleiben soll. */
export function themeToStylesheet(theme: DesignTheme): string {
  return `/* Aus den Einstellungen übernommen. */\n${themeToCss(theme)}\n`;
}

/* -------------------------------------------------------------- Ableitung --- */

/**
 * Setzt eine Farbe und, wenn sie eine Bedeutung trägt, ihre vier Verwandten.
 *
 * Ohne das bliebe die ruhige Fläche einer umgefärbten Bedeutung in der alten
 * Farbe stehen - man stellt Erfolg auf Violett und die Hinweiskästen bleiben
 * grün.
 */
export function setColor(
  theme: DesignTheme,
  spec: ColorSpec,
  mode: Mode,
  value: Oklch
): DesignTheme {
  const tokens: Tokens = { ...theme[mode] };

  if (spec.family) {
    for (const [suffix, color] of Object.entries(deriveFamily(value, mode))) {
      tokens[`${spec.token}${suffix}`] = formatOklch(color);
    }
    // Der Fokusring folgt der Markenfarbe, so wie in `app.css`.
    if (spec.token === 'primary') tokens.ring = formatOklch(value);
  } else {
    tokens[spec.token] = formatOklch(value);
  }

  return { ...theme, [mode]: tokens };
}

export function clearColor(theme: DesignTheme, spec: ColorSpec, mode: Mode): DesignTheme {
  const tokens: Tokens = { ...theme[mode] };
  for (const key of Object.keys(tokens)) {
    if (key === spec.token || key.startsWith(`${spec.token}-`)) delete tokens[key];
  }
  if (spec.token === 'primary') delete tokens.ring;
  return { ...theme, [mode]: tokens };
}

/** Ob überhaupt etwas vom Standard abweicht - entscheidet, ob
 *  „Zurücksetzen" und „Als CSS" etwas zu tun haben. */
export function hasChanges(theme: DesignTheme): boolean {
  return (
    Object.keys(theme.base ?? {}).length > 0 ||
    Object.keys(theme.light ?? {}).length > 0 ||
    Object.keys(theme.dark ?? {}).length > 0 ||
    (theme.css ?? '').trim().length > 0
  );
}
