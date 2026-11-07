import { describe, expect, it } from 'vitest';
import type { RegisteredWidget } from '#core/shell/widgets.ts';
import {
  addWidget,
  boardFromPreset,
  edgeScroll,
  gridSpans,
  moveWidget,
  parseState,
  place,
  removeWidget,
  resizedWidth,
  resizeWidget,
  shiftWidget,
  sizeName,
  type Board
} from './layout';

const load = async () => ({ default: (() => {}) as never });
function w(type: string, extra: Partial<RegisteredWidget> = {}): RegisteredWidget {
  return { type, module: type.split('.')[0], title: type, description: '', icon: 'Box', category: 'kpi', sizes: ['s', 'm'], load, ...extra };
}

const board = (...ids: string[]): Board => ({
  id: 'b',
  name: 'B',
  widgets: ids.map((id) => ({ id, type: 'x.y', w: 3, h: 2 }))
});
const ids = (b: Board) => b.widgets.map((x) => x.id);

describe('Anordnung', () => {
  it('verschieben, schieben, entfernen, hinzufügen', () => {
    expect(ids(moveWidget(board('a', 'b', 'c'), 'a', 2))).toEqual(['b', 'c', 'a']);
    expect(ids(moveWidget(board('a', 'b', 'c'), 'c', 0))).toEqual(['c', 'a', 'b']);
    expect(ids(shiftWidget(board('a', 'b', 'c'), 'b', -1))).toEqual(['b', 'a', 'c']);
    expect(ids(shiftWidget(board('a', 'b'), 'a', -5))).toEqual(['a', 'b']);
    expect(ids(removeWidget(board('a', 'b'), 'a'))).toEqual(['b']);
    expect(ids(addWidget(board('a'), { id: 'z', type: 'x.y', w: 3, h: 2 }))).toEqual(['a', 'z']);
  });

  it('Grösse bleibt in den Grenzen des Widgets', () => {
    const def = w('x.y', { minSize: { w: 3, h: 2 }, maxSize: { w: 6, h: 4 } });
    const b = resizeWidget(board('a'), 'a', { w: 12, h: 1 }, def);
    expect(b.widgets[0]).toMatchObject({ w: 6, h: 2 });
  });

  it('ein neues Exemplar bekommt die Vorgabegrösse', () => {
    expect(place(w('x.y', { sizes: ['m'] }))).toMatchObject({ type: 'x.y', w: 6, h: 3 });
    expect(sizeName({ w: 6, h: 3 })).toBe('m');
    expect(sizeName({ w: 5, h: 3 })).toBeNull();
  });
});

describe('Vorlagen und Gespeichertes', () => {
  it('eine Vorlage nimmt nur, was angemeldet ist', () => {
    const b = boardFromPreset('uebersicht', [w('dashboard.clock')]);
    expect(b.widgets.map((x) => x.type)).toEqual(['dashboard.clock']);
  });

  it('„typ*“ legt eine Kachel je Variante an', () => {
    const app = w('dashboard.app', {
      variants: () => [
        { title: 'App: A', config: { app: 'a' } },
        { title: 'App: B', config: { app: 'b' } }
      ]
    });
    const b = boardFromPreset('uebersicht', [app]);
    expect(b.widgets.map((x) => [x.type, x.config?.app])).toEqual([
      ['dashboard.app', 'a'],
      ['dashboard.app', 'b']
    ]);
  });

  it('keine Vorlage zeigt Beispielzahlen - auch wenn die Erweiterung an ist', () => {
    const sample = ['dashboard.beispiele.kpi', 'dashboard.beispiele.chart', 'dashboard.beispiele.activity'].map((type) => w(type));
    for (const preset of ['uebersicht', 'betrieb', 'kennzahlen', 'leer']) {
      expect(boardFromPreset(preset, [...sample, w('crm.leads'), w('kpi.insight')]).widgets.map((x) => x.type)).not.toContain('dashboard.beispiele.kpi');
      expect(boardFromPreset(preset, sample).widgets).toEqual([]);
    }
    expect(boardFromPreset('kennzahlen', [w('crm.leads'), w('kpi.insight')]).widgets.map((x) => x.type)).toEqual(['crm.leads', 'kpi.insight']);
  });

  it('nichts Gespeichertes ergibt die Übersicht', () => {
    const s = parseState(null, [w('dashboard.apps')]);
    expect(s.boards).toHaveLength(1);
    expect(s.active).toBe(s.boards[0].id);
  });

  it('kaputte Einträge fallen weg, unbekannte Typen bleiben', () => {
    const s = parseState(
      {
        active: 'gibtsnicht',
        boards: [{ id: 'b1', name: '', widgets: [{ id: 'a', type: 'weg.widget', w: 40, h: 2 }, null, { id: 3 }] }]
      },
      []
    );
    expect(s.active).toBe('b1');
    expect(s.boards[0].name).toBe('Seite');
    expect(s.boards[0].widgets).toEqual([{ id: 'a', type: 'weg.widget', w: 12, h: 2 }]);
  });

  it('umgezogene Widgets stehen unter ihrem neuen Typ, mit umgeschriebenen Einstellungen', () => {
    const s = parseState(
      {
        active: 'b1',
        boards: [
          {
            id: 'b1',
            name: 'B',
            widgets: [
              { id: 'a', type: 'alt.kachel', w: 3, h: 2, config: { app: 7 } },
              { id: 'b', type: 'alt.raster', w: 6, h: 4 },
              { id: 'c', type: 'x.y', w: 3, h: 2 }
            ]
          }
        ]
      },
      [],
      [
        { from: 'alt.kachel', to: 'neu.kachel', config: (old) => ({ app: `alt.${old.app}` }) },
        { from: 'alt.raster', to: 'neu.raster' }
      ]
    );
    expect(s.boards[0].widgets).toEqual([
      { id: 'a', type: 'neu.kachel', w: 3, h: 2, config: { app: 'alt.7' } },
      { id: 'b', type: 'neu.raster', w: 6, h: 4 },
      { id: 'c', type: 'x.y', w: 3, h: 2 }
    ]);
  });
});

describe('Handy (Dashboard 1.0)', () => {
  it('zwei Spalten: kleine Widgets zu zweit, alles andere über die ganze Breite', () => {
    expect(gridSpans({ w: 2, h: 1 }).w2).toBe(1);
    expect(gridSpans({ w: 3, h: 2 }).w2).toBe(1);
    expect(gridSpans({ w: 4, h: 2 }).w2).toBe(2);
    expect(gridSpans({ w: 12, h: 4 })).toEqual({ w12: 12, w6: 6, w2: 2, h: 4 });
    expect(gridSpans({ w: 2, h: 1 }).w6).toBe(2);
  });

  it('Breite ziehen am Handy kennt nur halb und ganz und ändert den Rechner so wenig wie möglich', () => {
    expect(resizedWidth(3, 1, 2)).toBe(6);
    expect(resizedWidth(3, 5, 2)).toBe(6);
    expect(resizedWidth(3, 0, 2)).toBe(3);
    expect(resizedWidth(3, -1, 2)).toBe(3);
    expect(resizedWidth(8, -1, 2)).toBe(3);
    expect(resizedWidth(8, 0, 2)).toBe(8);
    expect(resizedWidth(8, 1, 2)).toBe(8);
    expect(resizedWidth(2, 1, 2)).toBe(6);
  });

  it('Breite ziehen mit 6 und 12 Spalten wie bisher', () => {
    expect(resizedWidth(3, 1, 12)).toBe(4);
    expect(resizedWidth(6, -1, 6)).toBe(4);
  });

  it('rollt nur nahe am Rand, schneller je näher', () => {
    expect(edgeScroll(400, 844)).toBe(0);
    expect(edgeScroll(72, 844)).toBe(0);
    expect(edgeScroll(36, 844)).toBe(-9);
    expect(edgeScroll(0, 844)).toBe(-18);
    expect(edgeScroll(-20, 844)).toBe(-18);
    expect(edgeScroll(844, 844)).toBe(18);
    expect(edgeScroll(800, 844)).toBeGreaterThan(0);
    expect(edgeScroll(10, 0)).toBe(0);
  });
});
