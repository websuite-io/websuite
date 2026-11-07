/**
 * Zwischen dem, was ein Farbwähler liefert, und dem, was in `app.css` steht.
 *
 * Die Tokens sind seit der Umstellung auf shadcn-svelte vollständige
 * `oklch()`-Ausdrücke (`oklch(0.623 0.1688 149.18)`) und keine Zahlentripel
 * mehr. Vorher stand im Token nur `142 76% 36%` und die Funktion sass in
 * `@theme inline` als `hsl(var(--success))`; jetzt ist es umgekehrt - die
 * Farbfunktion steht im Wert, `@theme inline` reicht ihn nur durch. Das ist
 * die Form, in der die CLI ihre Komponenten ausliefert, und zwei Formen
 * nebeneinander wären eine Fehlerquelle ohne Gegenwert.
 *
 * Warum OKLCH und nicht HSL: In HSL heisst „gleiche Helligkeit" nicht gleich
 * hell. Ein gelbes und ein blaues `50%` unterscheiden sich für das Auge
 * dramatisch, und genau daran sind die abgeleiteten Stufen einer Familie
 * früher gescheitert - dieselbe Rechnung ergab bei Gelb eine blasse und bei
 * Blau eine fast schwarze Fläche. In OKLCH ist `l` wahrnehmungsbezogen, also
 * rechnet `deriveFamily` unten mit einer Zahl, die hält, was sie verspricht.
 *
 * Ein `<input type="color">` kennt nach wie vor nur Hex. Diese Datei ist die
 * Brücke, in beide Richtungen.
 */

export interface Oklch {
  /** 0-1, wahrnehmungsbezogene Helligkeit */
  l: number;
  /** 0 bis etwa 0.4, Buntheit */
  c: number;
  /** 0-360 */
  h: number;
}

/** `"oklch(0.623 0.1688 149.18)"` - die Schreibweise, die in den Tokens steht. */
export function formatOklch({ l, c, h }: Oklch): string {
  const round = (value: number, digits: number) => {
    const factor = 10 ** digits;
    return Math.round(value * factor) / factor;
  };
  const lightness = round(Math.min(1, Math.max(0, l)), 4);
  const chroma = round(Math.max(0, c), 4);
  if (chroma === 0) return `oklch(${lightness} 0 0)`;
  return `oklch(${lightness} ${chroma} ${round(((h % 360) + 360) % 360, 2)})`;
}

/**
 * Liest einen Tokenwert.
 *
 * Nimmt absichtlich auch das alte Tripel `142 76% 36%` an und rechnet es um:
 * In `localStorage` und in `UserSettings.theme` liegen Designs aus der Zeit
 * vor der Umstellung, und die sollen weiterleben statt still zu verschwinden.
 * Geschrieben wird nur noch `oklch()`.
 */
export function parseOklch(value: string): Oklch | null {
  const raw = (value ?? '').trim();

  const oklch = /^oklch\(\s*([\d.]+%?)\s+([\d.]+%?)\s+(-?[\d.]+)(?:deg)?\s*\)$/i.exec(raw);
  if (oklch) {
    const asNumber = (text: string, full: number) =>
      text.endsWith('%') ? (Number(text.slice(0, -1)) / 100) * full : Number(text);
    return {
      l: asNumber(oklch[1], 1),
      c: asNumber(oklch[2], 0.4),
      h: Number(oklch[3])
    };
  }

  const legacy = /^(-?[\d.]+)(?:deg)?\s+(-?[\d.]+)%\s+(-?[\d.]+)%$/.exec(raw);
  if (legacy) {
    return hslToOklch({ h: Number(legacy[1]), s: Number(legacy[2]), l: Number(legacy[3]) });
  }

  return null;
}

/** Nur für die Übernahme alter Designs - sonst wird nirgends in HSL gerechnet. */
interface Hsl {
  h: number;
  s: number;
  l: number;
}

function hslToRgb({ h, s, l }: Hsl): [number, number, number] {
  const hue = (((h % 360) + 360) % 360) / 360;
  const sat = Math.min(100, Math.max(0, s)) / 100;
  const lum = Math.min(100, Math.max(0, l)) / 100;
  if (sat === 0) return [lum, lum, lum];

  const q = lum < 0.5 ? lum * (1 + sat) : lum + sat - lum * sat;
  const p = 2 * lum - q;
  const channel = (t: number) => {
    const shifted = (t % 1 + 1) % 1;
    if (shifted < 1 / 6) return p + (q - p) * 6 * shifted;
    if (shifted < 1 / 2) return q;
    if (shifted < 2 / 3) return p + (q - p) * (2 / 3 - shifted) * 6;
    return p;
  };
  return [channel(hue + 1 / 3), channel(hue), channel(hue - 1 / 3)];
}

export function hslToOklch(hsl: Hsl): Oklch {
  return rgbToOklch(...hslToRgb(hsl));
}

/* ------------------------------------------------- sRGB <-> OKLCH --- */

const toLinear = (value: number) =>
  value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;

const toGamma = (value: number) =>
  value <= 0.0031308 ? value * 12.92 : 1.055 * value ** (1 / 2.4) - 0.055;

const cbrt = (value: number) => (value < 0 ? -((-value) ** (1 / 3)) : value ** (1 / 3));

function rgbToOklch(red: number, green: number, blue: number): Oklch {
  const r = toLinear(red);
  const g = toLinear(green);
  const b = toLinear(blue);

  const long = cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const medium = cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const short = cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);

  const l = 0.2104542553 * long + 0.793617785 * medium - 0.0040720468 * short;
  const a = 1.9779984951 * long - 2.428592205 * medium + 0.4505937099 * short;
  const bb = 0.0259040371 * long + 0.7827717662 * medium - 0.808675766 * short;

  return {
    l,
    c: Math.hypot(a, bb),
    h: ((Math.atan2(bb, a) * 180) / Math.PI + 360) % 360
  };
}

/**
 * Zurück nach sRGB.
 *
 * OKLCH kann mehr Farben benennen, als ein Bildschirm darstellt - jenseits
 * davon werden die Kanäle schlicht beschnitten. Für einen Farbwähler ist das
 * richtig: man bekommt die nächstliegende darstellbare Farbe statt einer
 * Fehlermeldung über einen Farbraum, von dem niemand gesprochen hat.
 */
function oklchToRgb({ l, c, h }: Oklch): [number, number, number] {
  const radians = (h * Math.PI) / 180;
  const a = c * Math.cos(radians);
  const b = c * Math.sin(radians);

  const long = (l + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const medium = (l - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const short = (l - 0.0894841775 * a - 1.291485548 * b) ** 3;

  const clamp = (value: number) => Math.min(1, Math.max(0, value));
  return [
    clamp(toGamma(4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short)),
    clamp(toGamma(-1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short)),
    clamp(toGamma(-0.0041960863 * long - 0.7034186147 * medium + 1.707614701 * short))
  ];
}

export function hexToOklch(hex: string): Oklch | null {
  const match = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec((hex ?? '').trim());
  if (!match) return null;

  const raw = match[1].length === 3 ? match[1].replace(/./g, (c) => c + c) : match[1];
  return rgbToOklch(
    parseInt(raw.slice(0, 2), 16) / 255,
    parseInt(raw.slice(2, 4), 16) / 255,
    parseInt(raw.slice(4, 6), 16) / 255
  );
}

export function oklchToHex(color: Oklch): string {
  const byte = (value: number) =>
    Math.round(value * 255)
      .toString(16)
      .padStart(2, '0');
  const [r, g, b] = oklchToRgb(color);
  return `#${byte(r)}${byte(g)}${byte(b)}`;
}

/* --------------------------------------------------------- Familien --- */

/**
 * Die fünf Stufen einer Bedeutungsfamilie aus einer einzigen Farbe.
 *
 * `--success` und seine vier Verwandten unterscheiden sich in `app.css` fast
 * nur in Helligkeit und Buntheit, nicht im Farbton - genau deshalb reicht im
 * Einstellungsdialog ein Farbfeld je Bedeutung, und die ruhige Fläche, die
 * Schrift darauf und der Rahmen fallen daraus ab. Wer eine der Stufen einzeln
 * anders haben will, überschreibt sie im Editor.
 *
 * Die Zielwerte sind an den von Hand gesetzten Familien in `app.css`
 * abgelesen, nicht erfunden: eine abgeleitete Familie soll aussehen wie die
 * ausgelieferten, sonst fällt die eine umgefärbte Bedeutung aus dem Rahmen.
 */
export function deriveFamily(base: Oklch, mode: 'light' | 'dark'): Record<string, Oklch> {
  const h = base.h;

  if (mode === 'light') {
    return {
      '': base,
      // Helle Flächen tragen dunkle Schrift, dunkle tragen weisse. Die Grenze
      // liegt dort, wo Weiss auf der Fläche unlesbar wird.
      '-foreground':
        base.l > 0.72 ? { l: 0.3, c: Math.min(base.c * 0.45, 0.08), h } : { l: 1, c: 0, h: 0 },
      '-subtle': { l: 0.979, c: Math.min(base.c * 0.11, 0.022), h },
      '-subtle-foreground': { l: Math.max(0.42, base.l * 0.82), c: base.c * 0.95, h },
      '-border': { l: 0.9, c: base.c * 0.45, h }
    };
  }

  // Im Dunkeln dreht sich das Verhältnis um: die ruhige Fläche ist die
  // dunkelste Stufe, die Schrift darauf die hellste.
  return {
    '': base,
    '-foreground':
      base.l > 0.62 ? { l: 0.26, c: Math.min(base.c * 0.35, 0.07), h } : { l: 1, c: 0, h: 0 },
    '-subtle': { l: 0.26, c: base.c * 0.25, h },
    '-subtle-foreground': { l: 0.88, c: base.c * 0.65, h },
    '-border': { l: 0.4, c: base.c * 0.37, h }
  };
}
