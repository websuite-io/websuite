import { describe, expect, it } from 'vitest';
import { activeModule, type ModuleEntry } from './registry';
import { clampSize, collectWidgetMoves, collectWidgets, widgetConfig, widgetHref, WidgetRegistryError, type WidgetDefinition } from './widgets';

const load = async () => ({ default: (() => {}) as never });

function widget(type: string, extra: Partial<WidgetDefinition> = {}): WidgetDefinition {
  return { type, title: type, description: '', icon: 'Box', category: 'kpi', sizes: ['s'], load, ...extra };
}

describe('Widgets anmelden', () => {
  it('sammelt die Widgets aller Module mit ihrem Modul', () => {
    const list = collectWidgets([
      { id: 'scripts', widgets: [widget('scripts.due')] },
      { id: 'crm', widgets: [widget('crm.leads'), widget('crm.calls')] },
      { id: 'leer' }
    ]);
    expect(list.map((w) => [w.type, w.module])).toEqual([
      ['scripts.due', 'scripts'],
      ['crm.leads', 'crm'],
      ['crm.calls', 'crm']
    ]);
  });

  it('ein Typ gehört genau einem Modul und beginnt mit seinem Namen', () => {
    expect(() =>
      collectWidgets([
        { id: 'a', widgets: [widget('a.x')] },
        { id: 'a2', widgets: [widget('a.x')] }
      ])
    ).toThrow(WidgetRegistryError);
    expect(() => collectWidgets([{ id: 'crm', widgets: [widget('scripts.due')] }])).toThrow(/Modulnamen/);
  });

  it('einen Umzug meldet nur das Modul, dem der alte Typ gehörte', () => {
    const move = { from: 'alt.kachel', to: 'neu.kachel' };
    expect(collectWidgetMoves([{ id: 'alt', widgetMoves: [move] }, { id: 'leer' }])).toEqual([move]);
    expect(() => collectWidgetMoves([{ id: 'neu', widgetMoves: [move] }])).toThrow(WidgetRegistryError);
  });

  it('Grössen bleiben im Raster und in den Grenzen des Widgets', () => {
    expect(clampSize({ w: 20, h: 0 })).toEqual({ w: 12, h: 1 });
    expect(clampSize({ w: 1, h: 9 }, { minSize: { w: 3, h: 2 }, maxSize: { w: 6, h: 4 } })).toEqual({ w: 3, h: 4 });
    expect(clampSize({ w: 4.6, h: 2.4 })).toEqual({ w: 5, h: 2 });
  });

  it('Einstellungen: Vorgaben, darüber das Gespeicherte', () => {
    expect(widgetConfig({ defaults: { a: 1, b: 2 } }, { b: 3 })).toEqual({ a: 1, b: 3 });
    expect(widgetConfig(undefined, undefined)).toEqual({});
  });
});

describe('System-Module', () => {
  it('haben keine Adresse und markieren keine', () => {
    const entries: ModuleEntry[] = [
      { id: 'dashboard', label: 'Dashboard', icon: 'Box', href: '', order: 0, kind: 'system' },
      { id: 'crm', label: 'CRM', icon: 'Box', href: '/crm', order: 1 }
    ];
    expect(activeModule(entries, '/crm/lead/1')?.id).toBe('crm');
    expect(activeModule(entries, '/dashboard')).toBeNull();
  });
});

describe('widgetHref', () => {
  it('nimmt nur Pfade der App, fest oder aus den Einstellungen', () => {
    expect(widgetHref({ href: '/crm' }, {})).toBe('/crm');
    expect(widgetHref({ href: (c: Record<string, unknown>) => `/kpi/${c.id}` }, { id: 'x' })).toBe('/kpi/x');
    expect(widgetHref({ href: 'https://fremd.example' }, {})).toBeUndefined();
    expect(widgetHref({ href: '//fremd.example' }, {})).toBeUndefined();
    expect(widgetHref({}, {})).toBeUndefined();
  });
});
