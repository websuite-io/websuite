import { beforeEach, describe, expect, it } from 'vitest';
import {
  MIN_HEIGHT,
  MIN_WIDTH,
  TITLEBAR_HEIGHT,
  WindowRegistryError,
  WindowStack,
  collectWindows,
  restoreWindows,
  type Area,
  type ManagedWindow,
  type OpenSpec,
  type WindowDefinition
} from './windows';

/*
 * Übernommen aus dem WebSuite-Frontend (`src/lib/windows/manager.test.ts`,
 * 28 Tests). Statt `window.innerWidth` bekommt der Stapel seine Fläche
 * geliehen - die Fläche unter der Kopfzeile -, und statt `url`/`appId`/`section`
 * stehen `params`.
 */

const ADMIN: OpenSpec = { id: 'admin', kind: 'test.admin', title: 'Administration' };
const OTHER: OpenSpec = { id: 'other', kind: 'test.admin', title: 'Zweites Fenster' };

let area: Area;
let stack: WindowStack;
let list: ManagedWindow[];

beforeEach(() => {
  area = { width: 1440, height: 900 };
  list = [];
  stack = new WindowStack(list, () => area);
});

describe('Öffnen', () => {
  it('ein neues Fenster steht in der Mitte', () => {
    stack.open({ ...ADMIN, width: 800, height: 600 });
    const win = stack.get('admin')!;
    expect(win.width).toBe(800);
    expect(win.x).toBe((1440 - 800) / 2);
    expect(win.state).toBe('normal');
  });

  it('dasselbe Fenster geht nicht zweimal auf, es kommt nach vorn', () => {
    stack.open(ADMIN);
    stack.open(OTHER);
    stack.open(ADMIN);
    expect(list).toHaveLength(2);
    expect(stack.topmost?.id).toBe('admin');
  });

  it('ein minimiertes Fenster kommt zurück statt eines zweiten', () => {
    stack.open(ADMIN);
    stack.minimize('admin');
    stack.open(ADMIN);
    expect(stack.get('admin')!.state).toBe('normal');
  });

  it('ein zweites gleich grosses Fenster rückt versetzt auf', () => {
    stack.open({ ...ADMIN, width: 800, height: 600 });
    stack.open({ ...OTHER, width: 800, height: 600 });
    const a = stack.get('admin')!;
    const b = stack.get('other')!;
    expect([b.x - a.x, b.y - a.y]).toEqual([32, 32]);
  });

  it('versetzt nur so weit, wie die Fläche reicht', () => {
    area = { width: 900, height: 700 };
    for (let i = 0; i < 10; i++) stack.open({ id: `w${i}`, kind: 'test.admin', title: 'W', width: 800, height: 600 });
    for (const win of list) {
      expect(win.x + win.width).toBeLessThanOrEqual(900);
      expect(win.y + win.height).toBeLessThanOrEqual(700);
    }
  });

  it('nie grösser als die Fläche', () => {
    area.width = 600;
    stack.open({ ...ADMIN, width: 2000, height: 2000 });
    expect(stack.get('admin')!.width).toBeLessThanOrEqual(600);
  });
});

describe('Minimieren, Maximieren, Schliessen', () => {
  it('minimiert ist weg vom Schirm, aber noch in der Taskleiste', () => {
    stack.open(ADMIN);
    stack.minimize('admin');
    expect(stack.visible).toHaveLength(0);
    expect(list).toHaveLength(1);
  });

  it('Maximieren und Wiederherstellen bringt die alte Lage zurück', () => {
    stack.open({ ...ADMIN, width: 800, height: 600 });
    const before = { ...stack.get('admin')! };
    stack.toggleMaximize('admin');
    expect(stack.get('admin')!.state).toBe('maximized');
    stack.toggleMaximize('admin');
    const after = stack.get('admin')!;
    expect(after.state).toBe('normal');
    expect([after.x, after.y, after.width, after.height]).toEqual([
      before.x,
      before.y,
      before.width,
      before.height
    ]);
  });

  it('maximiert lässt es sich nicht verschieben', () => {
    stack.open(ADMIN);
    stack.toggleMaximize('admin');
    stack.setGeometry('admin', { x: 5, y: 5 });
    expect(stack.get('admin')!.x).not.toBe(5);
  });

  it('Schliessen nimmt das Fenster ganz weg', () => {
    stack.open(ADMIN);
    stack.close('admin');
    expect(stack.get('admin')).toBeUndefined();
    expect(list).toHaveLength(0);
  });
});

describe('Reihenfolge', () => {
  it('vorn ist das höchste z, nicht das letzte der Liste', () => {
    // Die Liste bleibt in der Reihenfolge des Öffnens - Umsortieren verschöbe
    // DOM-Knoten und bräche ein laufendes Ziehen ab.
    stack.open(ADMIN);
    stack.open(OTHER);
    stack.focus('admin');
    expect(list.map((w) => w.id)).toEqual(['admin', 'other']);
    expect(stack.topmost?.id).toBe('admin');
  });

  it('ein minimiertes Fenster ist nie vorn', () => {
    stack.open(ADMIN);
    stack.minimize('admin');
    expect(stack.topmost).toBeUndefined();
  });
});

describe('Klick in der Taskleiste', () => {
  it('öffnet, wenn nichts offen ist', () => {
    stack.toggle(ADMIN);
    expect(stack.get('admin')!.state).toBe('normal');
  });

  it('minimiert, wenn es schon vorn ist', () => {
    stack.toggle(ADMIN);
    stack.toggle(ADMIN);
    expect(stack.get('admin')!.state).toBe('minimized');
  });

  it('holt ein minimiertes zurück', () => {
    stack.toggle(ADMIN);
    stack.toggle(ADMIN);
    stack.toggle(ADMIN);
    expect(stack.get('admin')!.state).toBe('normal');
  });

  it('holt nach vorn statt zu minimieren, wenn ein anderes vorn ist', () => {
    stack.open(ADMIN);
    stack.open(OTHER);
    stack.toggle(ADMIN);
    expect(stack.get('admin')!.state).toBe('normal');
    expect(stack.topmost?.id).toBe('admin');
  });
});

describe('Lage begrenzen', () => {
  it('nicht kleiner als die Mindestgrösse', () => {
    stack.open(ADMIN);
    stack.setGeometry('admin', { width: 10, height: 10 });
    const win = stack.get('admin')!;
    expect(win.width).toBe(MIN_WIDTH);
    expect(win.height).toBe(MIN_HEIGHT);
  });

  it('ein Stück der Titelleiste bleibt erreichbar', () => {
    stack.open({ ...ADMIN, width: 800, height: 600 });
    stack.setGeometry('admin', { x: -5000, y: -5000 });
    const win = stack.get('admin')!;
    expect(win.x).toBeGreaterThan(-win.width);
    expect(win.y).toBe(0);

    stack.setGeometry('admin', { x: 99999, y: 99999 });
    expect(stack.get('admin')!.x).toBeLessThan(1440);
    expect(stack.get('admin')!.y).toBeLessThan(900);
  });
});

describe('die Fläche unter der Kopfzeile', () => {
  it('ein neues Fenster passt auf die Fläche', () => {
    area.height = 900 - 56;
    stack.open({ ...ADMIN, width: 800, height: 5000 });
    const win = stack.get('admin')!;
    expect(win.y + win.height).toBeLessThanOrEqual(area.height);
  });

  it('die Titelleiste lässt sich nicht unter die Unterkante ziehen', () => {
    area.height = 900 - 56;
    stack.open(ADMIN);
    stack.setGeometry('admin', { y: 99999 });
    expect(stack.get('admin')!.y).toBeLessThanOrEqual(area.height - TITLEBAR_HEIGHT);
  });

  it('auf einer winzigen Fläche bleibt es bedienbar', () => {
    area = { width: 320, height: 200 };
    stack.open(ADMIN);
    const win = stack.get('admin')!;
    expect(win.width).toBeLessThanOrEqual(320);
    expect(win.height).toBeLessThanOrEqual(200);
  });

  it('z wird neu gezählt statt hochgezählt - es steigt nie über die Kopfzeile', () => {
    stack.open(ADMIN);
    stack.open(OTHER);
    for (let i = 0; i < 200; i++) stack.focus(i % 2 === 0 ? 'admin' : 'other');
    expect(list.map((w) => w.z).sort()).toEqual([1, 2]);
  });
});

describe('Fenster mit Parametern', () => {
  const LINK: OpenSpec = {
    id: 'link-7',
    kind: 'test.link',
    title: 'OpenMoto Website',
    params: { url: 'https://openmoto.de', description: 'Unsere Webseite' }
  };
  const APP: OpenSpec = { id: 'app-nextcloud', kind: 'test.app', title: 'Nextcloud', params: { appId: 'nextcloud' } };

  it('behält Art und Parameter', () => {
    stack.open(LINK);
    const win = stack.get('link-7')!;
    expect(win.kind).toBe('test.link');
    expect(win.params).toEqual({ url: 'https://openmoto.de', description: 'Unsere Webseite' });
  });

  it('ohne Parameter ist params leer, nicht undefined', () => {
    stack.open(ADMIN);
    expect(stack.get('admin')!.params).toEqual({});
  });

  it('verschiedene Kennungen bekommen eigene Fenster', () => {
    stack.open(APP);
    stack.open({ ...APP, id: 'app-matrix', title: 'Matrix', params: { appId: 'matrix' } });
    expect(list.map((w) => w.params.appId)).toEqual(['nextcloud', 'matrix']);
  });

  it('erneut öffnen mit Parametern springt dorthin statt ein zweites Fenster', () => {
    stack.open(APP);
    stack.open({ ...APP, params: { section: 'files:module' } });
    expect(list).toHaveLength(1);
    expect(stack.get('app-nextcloud')!.params).toEqual({ appId: 'nextcloud', section: 'files:module' });
  });

  it('setTitle ändert den Titel', () => {
    stack.open(APP);
    stack.setTitle('app-nextcloud', 'Nextcloud – Dateien');
    expect(stack.get('app-nextcloud')!.title).toBe('Nextcloud – Dateien');
  });

  it('closeAll leert die Liste an Ort und Stelle', () => {
    stack.open(APP);
    stack.open(LINK);
    stack.closeAll();
    expect(list).toHaveLength(0);
  });
});

describe('collectWindows', () => {
  const load = () => Promise.resolve({ default: (() => {}) as never });
  const art = (kind: string, extra: Partial<WindowDefinition> = {}): WindowDefinition => ({
    kind,
    title: kind,
    load,
    ...extra
  });

  it('sammelt die Arten mit ihrem Modul', () => {
    const out = collectWindows([
      { id: 'desktop', windows: [art('desktop.page', { opensPages: true }), art('desktop.link')] },
      { id: 'crm' }
    ]);
    expect(out.map((w) => [w.kind, w.module])).toEqual([
      ['desktop.page', 'desktop'],
      ['desktop.link', 'desktop']
    ]);
  });

  it('eine Art ohne Modulnamen vorn scheitert', () => {
    expect(() => collectWindows([{ id: 'crm', windows: [art('lead')] }])).toThrow(WindowRegistryError);
  });

  it('eine doppelte Art scheitert', () => {
    expect(() =>
      collectWindows([{ id: 'crm', windows: [art('crm.lead'), art('crm.lead')] }])
    ).toThrow(WindowRegistryError);
  });

  it('nur eine Art darf fremde Adressen öffnen', () => {
    expect(() =>
      collectWindows([
        { id: 'desktop', windows: [art('desktop.link', { opensLinks: true })] },
        { id: 'andere', windows: [art('andere.link', { opensLinks: true })] }
      ])
    ).toThrow(/Adressen öffnet schon/);
  });

  it('nur eine Art darf Seiten öffnen', () => {
    expect(() =>
      collectWindows([
        { id: 'desktop', windows: [art('desktop.page', { opensPages: true })] },
        { id: 'andere', windows: [art('andere.page', { opensPages: true })] }
      ])
    ).toThrow(/Seiten öffnet schon/);
  });
});

describe('restoreWindows', () => {
  const fenster = {
    id: 'page:/kpi', kind: 'desktop.page', title: 'KPI', icon: 'ChartColumn', params: { href: '/kpi' },
    state: 'normal', z: 3, x: 10, y: 20, width: 800, height: 600, restore: null
  };

  it('bringt gespeicherte Fenster zurück', () => {
    expect(restoreWindows([fenster])).toEqual([fenster]);
  });

  it('lässt als Seite im Fenster nur Pfade der App zu', () => {
    for (const href of ['//boese.example', 'https://boese.example', 'javascript:alert(1)', '/\\boese.example']) {
      expect(restoreWindows([{ ...fenster, params: { href } }])).toEqual([]);
    }
  });

  it('verwirft Unvollständiges und Unsinn', () => {
    expect(restoreWindows('x')).toEqual([]);
    expect(restoreWindows([{ ...fenster, state: 'riesig' }])).toEqual([]);
    expect(restoreWindows([{ ...fenster, width: 'breit' }])).toEqual([]);
    expect(restoreWindows([null, 3])).toEqual([]);
  });
});

describe('replace', () => {
  const fenster = (id: string, z: number) => ({
    id, kind: 'desktop.page', title: id, params: { href: '/kpi' },
    state: 'normal', z, x: 10, y: 20, width: 800, height: 600, restore: null
  });

  it('ersetzt die Fenster an Ort und Stelle und zählt z neu', () => {
    stack.open(ADMIN);
    const vorher = list;
    stack.replace([fenster('b', 9), fenster('a', 4)]);
    expect(list).toBe(vorher);
    expect(list.map((w) => [w.id, w.z])).toEqual([['b', 2], ['a', 1]]);
    expect(stack.topmost?.id).toBe('b');
  });

  it('eine doppelte Kennung zählt einmal, Unsinn fällt weg', () => {
    stack.replace([fenster('a', 1), fenster('a', 2), { ...fenster('c', 3), params: { href: '//boese.example' } }]);
    expect(list.map((w) => w.id)).toEqual(['a']);
  });

  it('nichts Gültiges heißt keine Fenster', () => {
    stack.open(ADMIN);
    stack.replace(null);
    expect(list).toHaveLength(0);
  });
});
