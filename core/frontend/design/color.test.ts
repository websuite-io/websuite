import { describe, it, expect } from 'vitest';
import { deriveFamily, formatOklch, hexToOklch, oklchToHex, parseOklch } from './color';

/**
 * Die Umrechnung sitzt zwischen dem Farbwähler und `app.css`. Verrutscht sie,
 * sieht man es nicht am Code, sondern erst daran, dass eine gewählte Farbe in
 * der Oberfläche eine andere ist.
 */

describe('parseOklch / formatOklch', () => {
  it('liest die Schreibweise der Tokens', () => {
    const value = parseOklch('oklch(0.623 0.1688 149.18)')!;
    expect(value.l).toBeCloseTo(0.623, 4);
    expect(value.c).toBeCloseTo(0.1688, 4);
    expect(value.h).toBeCloseTo(149.18, 2);
  });

  it('schreibt zurück, wie es stand', () => {
    expect(formatOklch({ l: 0.623, c: 0.1688, h: 149.18 })).toBe('oklch(0.623 0.1688 149.18)');
  });

  it('lässt den Farbton bei einer unbunten Farbe weg', () => {
    expect(formatOklch({ l: 1, c: 0, h: 217 })).toBe('oklch(1 0 0)');
  });

  it('lehnt ab, was keine Farbe ist', () => {
    expect(parseOklch('#ff0000')).toBeNull();
    expect(parseOklch('0.375rem')).toBeNull();
    expect(parseOklch('')).toBeNull();
  });

  /*
   * Der Grund, warum das alte Format überhaupt noch gelesen wird: In
   * `localStorage` und in `UserSettings.theme` liegen Designs aus der Zeit
   * davor. Sie sollen weiterleben, nicht still verschwinden.
   */
  it('nimmt das alte HSL-Tripel an und rechnet es um', () => {
    const white = parseOklch('0 0% 100%')!;
    expect(white.l).toBeCloseTo(1, 3);
    expect(white.c).toBeCloseTo(0, 3);

    const green = parseOklch('142 76% 36%')!;
    expect(green.l).toBeCloseTo(0.623, 2);
    expect(green.h).toBeCloseTo(149.2, 0);
  });
});

describe('hexToOklch / oklchToHex', () => {
  it('kennt die Eckfälle', () => {
    expect(oklchToHex(hexToOklch('#000000')!)).toBe('#000000');
    expect(oklchToHex(hexToOklch('#ffffff')!)).toBe('#ffffff');
  });

  it('versteht die Kurzschreibweise', () => {
    expect(hexToOklch('#f00')).toEqual(hexToOklch('#ff0000'));
  });

  it('kommt hin und zurück beim selben Wert an', () => {
    // Der Weg, den jede Farbe im Dialog nimmt: Token → Farbfeld → Token.
    for (const hex of ['#16a34a', '#f97316', '#ef4444', '#3b82f6', '#7c3aed']) {
      expect(oklchToHex(hexToOklch(hex)!)).toBe(hex);
    }
  });

  it('lehnt ab, was keine Farbe ist', () => {
    expect(hexToOklch('rot')).toBeNull();
    expect(hexToOklch('#12345')).toBeNull();
  });
});

describe('deriveFamily', () => {
  const base = { l: 0.623, c: 0.1688, h: 149.18 };

  it('behält den Farbton über die bunten Stufen', () => {
    for (const [step, value] of Object.entries(deriveFamily(base, 'light'))) {
      // Die Schrift auf der kräftigen Fläche ist absichtlich unbunt - bei
      // Buntheit null hat ein Farbton keine Bedeutung mehr.
      if (step === '-foreground') continue;
      expect(value.h).toBe(149.18);
    }
  });

  it('macht im Hellen eine sehr helle Fläche und dunkle Schrift darauf', () => {
    const family = deriveFamily(base, 'light');

    expect(family['-subtle'].l).toBeGreaterThan(0.95);
    expect(family['-subtle-foreground'].l).toBeLessThan(0.6);
  });

  it('dreht das Verhältnis im Dunkeln um', () => {
    const family = deriveFamily(base, 'dark');

    expect(family['-subtle'].l).toBeLessThan(0.35);
    expect(family['-subtle-foreground'].l).toBeGreaterThan(0.75);
  });

  it('setzt die Schrift auf der kräftigen Fläche nach deren Helligkeit', () => {
    // Auf Dunkelblau gehört weiße Schrift, auf Hellgelb dunkle.
    expect(deriveFamily({ l: 0.5, c: 0.19, h: 259 }, 'light')['-foreground'].l).toBe(1);
    expect(deriveFamily({ l: 0.88, c: 0.16, h: 95 }, 'light')['-foreground'].l).toBeLessThan(0.4);
  });

  it('nimmt der abgeleiteten Fläche die Buntheit, statt sie zu übernehmen', () => {
    // Sonst wäre der Hinweiskasten so kräftig wie der Knopf daneben.
    expect(deriveFamily(base, 'light')['-subtle'].c).toBeLessThan(base.c);
    expect(deriveFamily(base, 'dark')['-subtle'].c).toBeLessThan(base.c);
  });
});
