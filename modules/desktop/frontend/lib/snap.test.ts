import { describe, expect, it } from 'vitest';
import { MIN_WIDTH, TITLEBAR_HEIGHT } from '#core/shell/windows.ts';
import {
  BAR,
  CORNER,
  EDGE,
  LAYOUTS,
  availableLayouts,
  barGeometry,
  barHit,
  edgeTarget,
  hitTest,
  restoreUnderPointer,
  sameTarget,
  targetRect,
  zoneRect
} from './snap';

const area = { width: 1280, height: 752 };

describe('zoneRect', () => {
  it('teilt die Fläche in zwei Hälften ohne Lücke', () => {
    const left = zoneRect({ layout: 'halves', zone: 0 }, area);
    const right = zoneRect({ layout: 'halves', zone: 1 }, area);
    expect(left).toEqual({ x: 0, y: 0, width: 640, height: 752 });
    expect(right).toEqual({ x: 640, y: 0, width: 640, height: 752 });
  });

  it('rundet Drittel an den Kanten, damit sie genau aneinanderstossen', () => {
    const odd = { width: 1201, height: 700 };
    const zones = [0, 1, 2].map((zone) => zoneRect({ layout: 'thirds', zone }, odd));
    expect(zones[0].x).toBe(0);
    expect(zones[0].x + zones[0].width).toBe(zones[1].x);
    expect(zones[1].x + zones[1].width).toBe(zones[2].x);
    expect(zones[2].x + zones[2].width).toBe(1201);
  });

  it('zwei Drittel links, ein Drittel rechts', () => {
    expect(zoneRect({ layout: 'twoThirdsLeft', zone: 0 }, { width: 1200, height: 600 }).width).toBe(800);
    expect(zoneRect({ layout: 'twoThirdsLeft', zone: 1 }, { width: 1200, height: 600 })).toEqual({
      x: 800,
      y: 0,
      width: 400,
      height: 600
    });
  });

  it('Viertel unten rechts', () => {
    expect(zoneRect({ layout: 'quadrants', zone: 3 }, area)).toEqual({ x: 640, y: 376, width: 640, height: 376 });
  });

  it('maximieren ist die ganze Fläche', () => {
    expect(targetRect({ layout: 'maximize' }, area)).toEqual({ x: 0, y: 0, width: 1280, height: 752 });
  });
});

describe('availableLayouts', () => {
  it('bietet auf einem breiten Schirm alle Layouts', () => {
    expect(availableLayouts({ width: 1920, height: 1032 }).map((l) => l.id)).toEqual(LAYOUTS.map((l) => l.id));
  });

  it('lässt weg, was unter die Mindestgrösse fiele', () => {
    const ids = availableLayouts({ width: 800, height: 400 }).map((l) => l.id);
    expect(ids).toEqual(['halves']);
    expect(800 / 2).toBeGreaterThanOrEqual(MIN_WIDTH);
  });

  it('bietet unter zwei Mindestbreiten gar nichts', () => {
    expect(availableLayouts({ width: 700, height: 900 })).toEqual([]);
  });
});

describe('edgeTarget', () => {
  it('oben maximiert', () => {
    expect(edgeTarget({ x: 600, y: 0 }, area)).toEqual({ layout: 'maximize' });
    expect(edgeTarget({ x: 600, y: -30 }, area)).toEqual({ layout: 'maximize' });
  });

  it('links und rechts die Hälfte', () => {
    expect(edgeTarget({ x: 0, y: 400 }, area)).toEqual({ layout: 'halves', zone: 0 });
    expect(edgeTarget({ x: 1280 - EDGE, y: 400 }, area)).toEqual({ layout: 'halves', zone: 1 });
    expect(edgeTarget({ x: 1400, y: 400 }, area)).toEqual({ layout: 'halves', zone: 1 });
  });

  it('in den Ecken ein Viertel', () => {
    expect(edgeTarget({ x: 0, y: 0 }, area)).toEqual({ layout: 'quadrants', zone: 0 });
    expect(edgeTarget({ x: 1280, y: CORNER }, area)).toEqual({ layout: 'quadrants', zone: 1 });
    expect(edgeTarget({ x: 0, y: 752 }, area)).toEqual({ layout: 'quadrants', zone: 2 });
    expect(edgeTarget({ x: 1280, y: 740 }, area)).toEqual({ layout: 'quadrants', zone: 3 });
  });

  it('ohne Platz für Viertel bleibt es die Hälfte', () => {
    expect(edgeTarget({ x: 0, y: 0 }, { width: 800, height: 400 })).toEqual({ layout: 'halves', zone: 0 });
  });

  it('ohne Platz für Hälften dockt nichts seitlich an, oben maximiert es trotzdem', () => {
    const narrow = { width: 700, height: 600 };
    expect(edgeTarget({ x: 0, y: 300 }, narrow)).toBeNull();
    expect(edgeTarget({ x: 300, y: 0 }, narrow)).toEqual({ layout: 'maximize' });
  });

  it('mitten auf der Fläche kein Ziel', () => {
    expect(edgeTarget({ x: 600, y: 300 }, area)).toBeNull();
  });
});

describe('Leiste', () => {
  const bar = barGeometry(area, availableLayouts(area));

  it('steht oben in der Mitte', () => {
    expect(bar.rect.y).toBe(BAR.top);
    expect(bar.rect.x * 2 + bar.rect.width).toBeGreaterThanOrEqual(area.width - 1);
    expect(bar.rect.x * 2 + bar.rect.width).toBeLessThanOrEqual(area.width + 1);
    expect(bar.items).toHaveLength(LAYOUTS.length);
  });

  it('der Rand zum Maximieren bleibt über der Leiste frei', () => {
    expect(bar.rect.y).toBeGreaterThan(EDGE);
  });

  function centerOf(item: number, zone: number) {
    const it = bar.items[item];
    const z = it.zones[zone];
    return {
      x: bar.rect.x + it.rect.x + z.x + z.width / 2,
      y: bar.rect.y + it.rect.y + z.y + z.height / 2
    };
  }

  it('trifft den Bereich unter dem Zeiger', () => {
    expect(barHit(centerOf(0, 1), bar)).toEqual({ layout: 'halves', zone: 1 });
    expect(barHit(centerOf(3, 1), bar)).toEqual({ layout: 'thirds', zone: 1 });
    expect(barHit(centerOf(4, 2), bar)).toEqual({ layout: 'quadrants', zone: 2 });
  });

  it('zwischen den Bildern und daneben nichts', () => {
    const first = bar.items[0];
    const gap = { x: bar.rect.x + first.rect.x + first.rect.width + BAR.gap / 2, y: bar.rect.y + bar.rect.height / 2 };
    expect(barHit(gap, bar)).toBeNull();
    expect(barHit({ x: 10, y: 30 }, bar)).toBeNull();
  });

  it('die Leiste geht vor dem Rand, der Rand gilt neben ihr', () => {
    expect(hitTest(centerOf(1, 0), area, bar)).toEqual({ layout: 'twoThirdsLeft', zone: 0 });
    expect(hitTest({ x: 0, y: 400 }, area, bar)).toEqual({ layout: 'halves', zone: 0 });
    expect(hitTest({ x: 0, y: 400 }, area, null)).toEqual({ layout: 'halves', zone: 0 });
  });
});

describe('restoreUnderPointer', () => {
  it('hält den Zeiger im selben Verhältnis auf der Titelleiste', () => {
    const maximized = { x: 0, y: 0, width: 1280, height: 752 };
    const rect = restoreUnderPointer(maximized, { width: 800, height: 500 }, { x: 640, y: 10 });
    expect(rect).toEqual({ x: 240, y: 0, width: 800, height: 500 });
  });

  it('rechts angedockt, Zeiger am rechten Ende', () => {
    const right = { x: 640, y: 0, width: 640, height: 752 };
    const rect = restoreUnderPointer(right, { width: 400, height: 300 }, { x: 1216, y: 16 });
    // 90 % der Breite -> 360 px vom linken Rand des neuen Fensters
    expect(rect.x).toBe(1216 - 360);
    expect(rect.y).toBe(0);
  });

  it('der Abstand von oben bleibt in der Titelleiste', () => {
    const rect = restoreUnderPointer({ x: 0, y: 100, width: 500, height: 400 }, { width: 500, height: 400 }, {
      x: 250,
      y: 400
    });
    expect(rect.y).toBe(400 - TITLEBAR_HEIGHT);
  });
});

describe('sameTarget', () => {
  it('vergleicht Layout und Bereich', () => {
    expect(sameTarget(null, null)).toBe(true);
    expect(sameTarget({ layout: 'maximize' }, { layout: 'maximize' })).toBe(true);
    expect(sameTarget({ layout: 'halves', zone: 0 }, { layout: 'halves', zone: 0 })).toBe(true);
    expect(sameTarget({ layout: 'halves', zone: 0 }, { layout: 'halves', zone: 1 })).toBe(false);
    expect(sameTarget({ layout: 'halves', zone: 0 }, null)).toBe(false);
    expect(sameTarget({ layout: 'maximize' }, { layout: 'halves', zone: 0 })).toBe(false);
  });
});
