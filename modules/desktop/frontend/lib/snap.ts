import { MIN_HEIGHT, MIN_WIDTH, TITLEBAR_HEIGHT, type Area, type Rect } from '#core/shell/windows.ts';

/**
 * Andocken wie unter Windows - nur das Rechenbare, ohne `$state` und ohne DOM,
 * geprüft in `snap.test.ts`.
 *
 * Alle Lagen sind relativ zur Fläche der Fenster (unter der Kopfzeile), wie
 * `x`/`y` eines Fensters. Ein Layout teilt die Fläche in Bereiche; ein Fenster
 * dockt an genau einem Bereich an. Den Rand der Fläche (links, rechts, oben)
 * und die Leiste mit den Layouts oben in der Mitte prüft `hitTest()`.
 */

/** Ein Bereich als Bruchteil der Fläche, 0 … 1. */
export interface Fraction {
  x: number;
  y: number;
  width: number;
  height: number;
}

export type LayoutId = 'halves' | 'twoThirdsLeft' | 'twoThirdsRight' | 'thirds' | 'quadrants';

export interface SnapLayout {
  id: LayoutId;
  zones: Fraction[];
}

/** Wo ein Fenster andockt: ein Bereich eines Layouts. */
export interface SnapZone {
  layout: LayoutId;
  zone: number;
}

/** Was beim Loslassen geschieht: andocken oder maximieren. */
export type SnapTarget = SnapZone | { layout: 'maximize' };

const third = 1 / 3;

export const LAYOUTS: SnapLayout[] = [
  {
    id: 'halves',
    zones: [
      { x: 0, y: 0, width: 0.5, height: 1 },
      { x: 0.5, y: 0, width: 0.5, height: 1 }
    ]
  },
  {
    id: 'twoThirdsLeft',
    zones: [
      { x: 0, y: 0, width: 2 * third, height: 1 },
      { x: 2 * third, y: 0, width: third, height: 1 }
    ]
  },
  {
    id: 'twoThirdsRight',
    zones: [
      { x: 0, y: 0, width: third, height: 1 },
      { x: third, y: 0, width: 2 * third, height: 1 }
    ]
  },
  {
    id: 'thirds',
    zones: [
      { x: 0, y: 0, width: third, height: 1 },
      { x: third, y: 0, width: third, height: 1 },
      { x: 2 * third, y: 0, width: third, height: 1 }
    ]
  },
  {
    id: 'quadrants',
    zones: [
      { x: 0, y: 0, width: 0.5, height: 0.5 },
      { x: 0.5, y: 0, width: 0.5, height: 0.5 },
      { x: 0, y: 0.5, width: 0.5, height: 0.5 },
      { x: 0.5, y: 0.5, width: 0.5, height: 0.5 }
    ]
  }
];

export function layout(id: LayoutId): SnapLayout {
  return LAYOUTS.find((l) => l.id === id)!;
}

/**
 * Ein Bruchteil in Pixel. Gerundet wird an den Kanten, nicht an der Breite -
 * so stossen zwei Bereiche ohne Lücke und ohne Überlappung aneinander.
 */
export function scale(f: Fraction, box: Rect): Rect {
  const left = Math.round(box.x + f.x * box.width);
  const top = Math.round(box.y + f.y * box.height);
  const right = Math.round(box.x + (f.x + f.width) * box.width);
  const bottom = Math.round(box.y + (f.y + f.height) * box.height);
  return { x: left, y: top, width: right - left, height: bottom - top };
}

function full(area: Area): Rect {
  return { x: 0, y: 0, width: area.width, height: area.height };
}

/** Die Lage eines Bereichs auf der Fläche. */
export function zoneRect(zone: SnapZone, area: Area): Rect {
  return scale(layout(zone.layout).zones[zone.zone], full(area));
}

/** Die Vorschau zum Ziel: der Bereich, oder die ganze Fläche fürs Maximieren. */
export function targetRect(target: SnapTarget, area: Area): Rect {
  return target.layout === 'maximize' ? full(area) : zoneRect(target, area);
}

/**
 * Passt jedes Fenster des Layouts auf die Fläche, ohne unter die Mindestgrösse
 * zu fallen? Sonst schöbe `setGeometry` die Bereiche übereinander.
 */
export function fits(l: SnapLayout, area: Area): boolean {
  return l.zones.every((f) => {
    const r = scale(f, full(area));
    return r.width >= MIN_WIDTH && r.height >= MIN_HEIGHT;
  });
}

export function availableLayouts(area: Area): SnapLayout[] {
  return LAYOUTS.filter((l) => fits(l, area));
}

export function sameTarget(a: SnapTarget | null, b: SnapTarget | null): boolean {
  if (a === null || b === null) return a === b;
  if (a.layout === 'maximize' || b.layout === 'maximize') return a.layout === b.layout;
  return a.layout === b.layout && a.zone === b.zone;
}

/** So nah am Rand der Fläche dockt das Fenster an. */
export const EDGE = 8;
/** So nah an einer Ecke wird es ein Viertel statt einer Hälfte. */
export const CORNER = 64;

/**
 * Ziel am Rand der Fläche: oben maximieren, links und rechts die Hälfte, in den
 * Ecken links und rechts ein Viertel. Der Zeiger darf über den Rand hinaus
 * stehen (er ist eingefangen) - das zählt wie der Rand.
 */
export function edgeTarget(pointer: { x: number; y: number }, area: Area): SnapTarget | null {
  const left = pointer.x <= EDGE;
  const right = pointer.x >= area.width - EDGE;
  if (left || right) {
    const side = left ? 0 : 1;
    const quadrants = fits(layout('quadrants'), area);
    if (quadrants && pointer.y <= CORNER) return { layout: 'quadrants', zone: side };
    if (quadrants && pointer.y >= area.height - CORNER) return { layout: 'quadrants', zone: 2 + side };
    if (fits(layout('halves'), area)) return { layout: 'halves', zone: side };
    return null;
  }
  if (pointer.y <= EDGE) return { layout: 'maximize' };
  return null;
}

/** Maße der Leiste mit den Layouts. */
export const BAR = {
  /** Abstand zur Oberkante der Fläche - darüber bleibt der Rand zum Maximieren frei. */
  top: 12,
  padding: 6,
  gap: 6,
  thumbWidth: 56,
  thumbHeight: 36,
  /** Abstand der Bereiche in einem Vorschaubild. */
  inset: 1.5
};

export interface BarItem {
  layout: LayoutId;
  /** Das Vorschaubild, relativ zur Leiste. */
  rect: Rect;
  /** Die Bereiche, relativ zum Vorschaubild. */
  zones: Rect[];
}

export interface BarGeometry {
  /** Die Leiste auf der Fläche. */
  rect: Rect;
  items: BarItem[];
}

/** Die Lage der Leiste oben in der Mitte und ihrer Vorschaubilder. */
export function barGeometry(area: Area, layouts: SnapLayout[]): BarGeometry {
  const n = layouts.length;
  const width = n * BAR.thumbWidth + Math.max(0, n - 1) * BAR.gap + 2 * BAR.padding;
  const height = BAR.thumbHeight + 2 * BAR.padding;
  const thumb: Rect = { x: 0, y: 0, width: BAR.thumbWidth, height: BAR.thumbHeight };
  return {
    rect: { x: Math.round((area.width - width) / 2), y: BAR.top, width, height },
    items: layouts.map((l, i) => ({
      layout: l.id,
      rect: {
        x: BAR.padding + i * (BAR.thumbWidth + BAR.gap),
        y: BAR.padding,
        width: BAR.thumbWidth,
        height: BAR.thumbHeight
      },
      zones: l.zones.map((f) => {
        const r = scale(f, thumb);
        return {
          x: r.x + BAR.inset,
          y: r.y + BAR.inset,
          width: r.width - 2 * BAR.inset,
          height: r.height - 2 * BAR.inset
        };
      })
    }))
  };
}

function inside(p: { x: number; y: number }, r: Rect): boolean {
  return p.x >= r.x && p.x < r.x + r.width && p.y >= r.y && p.y < r.y + r.height;
}

/** Der Bereich der Leiste unter dem Zeiger. Zwischen den Bereichen eines Bildes zählt der nächste. */
export function barHit(pointer: { x: number; y: number }, bar: BarGeometry): SnapZone | null {
  if (!inside(pointer, bar.rect)) return null;
  const local = { x: pointer.x - bar.rect.x, y: pointer.y - bar.rect.y };
  for (const item of bar.items) {
    if (!inside(local, item.rect)) continue;
    const p = { x: local.x - item.rect.x, y: local.y - item.rect.y };
    let best = 0;
    let bestDistance = Infinity;
    item.zones.forEach((z, i) => {
      const dx = Math.max(z.x - p.x, 0, p.x - (z.x + z.width));
      const dy = Math.max(z.y - p.y, 0, p.y - (z.y + z.height));
      const distance = dx * dx + dy * dy;
      if (distance < bestDistance) {
        best = i;
        bestDistance = distance;
      }
    });
    return { layout: item.layout, zone: best };
  }
  return null;
}

/** Das Ziel unter dem Zeiger: erst die Leiste, dann der Rand. */
export function hitTest(
  pointer: { x: number; y: number },
  area: Area,
  bar: BarGeometry | null
): SnapTarget | null {
  return (bar && barHit(pointer, bar)) || edgeTarget(pointer, area);
}

/**
 * Ein angedocktes oder maximiertes Fenster wird weggezogen: es bekommt seine
 * alte Grösse zurück, und der Zeiger bleibt an derselben Stelle der
 * Titelleiste - im selben Verhältnis zur Breite, wie unter Windows.
 */
export function restoreUnderPointer(
  current: Rect,
  size: { width: number; height: number },
  pointer: { x: number; y: number }
): Rect {
  const ratio = current.width > 0 ? Math.min(1, Math.max(0, (pointer.x - current.x) / current.width)) : 0.5;
  const offsetY = Math.min(TITLEBAR_HEIGHT, Math.max(0, pointer.y - current.y));
  return {
    x: Math.round(pointer.x - ratio * size.width),
    y: Math.round(pointer.y - offsetY),
    width: size.width,
    height: size.height
  };
}
