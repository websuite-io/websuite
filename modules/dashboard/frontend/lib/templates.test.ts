import { describe, expect, it } from 'vitest';
import { boardFromTemplate, filterTemplates, ownTemplate, pickDefault, stateFromDefault, templateFromBoard, type BoardTemplate } from './templates';

const tpl = (over: Partial<BoardTemplate>): BoardTemplate => ({
  id: 't', name: 'Vertrieb', description: '', widgets: [], default_since: null, ...over
});

describe('Vorlagen für Seiten', () => {
  const board = {
    id: 'b-1',
    name: ' Start ',
    widgets: [
      { id: 'w-1', type: 'dashboard.clock', w: 3, h: 2 },
      { id: 'w-2', type: 'dashboard.tasks', w: 6, h: 3, config: { tasks: [{ id: 'x', text: 'A', done: false }] } }
    ]
  };

  it('macht aus einer Seite eine Vorlage mit neuen Kennungen und eigener Kopie der Einstellungen', () => {
    const template = templateFromBoard(board, ' Start ', ' kurz ');
    expect(template.name).toBe('Start');
    expect(template.description).toBe('kurz');
    expect(template.widgets.map((w) => w.type)).toEqual(['dashboard.clock', 'dashboard.tasks']);
    expect(template.widgets.map((w) => w.id)).not.toContain('w-1');
    (template.widgets[1].config!.tasks as { text: string }[])[0].text = 'geändert';
    expect((board.widgets[1].config!.tasks as { text: string }[])[0].text).toBe('A');
    expect(templateFromBoard(board, 'x'.repeat(100)).name).toHaveLength(80);
  });

  it('legt eine Kopie als neue Seite an - zwei Kopien kollidieren nicht', () => {
    const template = tpl({ widgets: board.widgets });
    const a = boardFromTemplate(template);
    const b = boardFromTemplate(template);
    expect(a.name).toBe('Vertrieb');
    expect(a.id).not.toBe(b.id);
    expect(a.widgets.map((w) => w.id)).not.toEqual(b.widgets.map((w) => w.id));
    expect(a.widgets.map((w) => [w.type, w.w, w.h])).toEqual([['dashboard.clock', 3, 2], ['dashboard.tasks', 6, 3]]);
  });

  it('nimmt aus einer kaputten Vorlage nur, was eine Anordnung tragen kann', () => {
    const broken = tpl({ widgets: [null, { id: 'w', type: 'dashboard.clock', w: 99, h: -1 }, { type: 'ohne-id' }] as never });
    const result = boardFromTemplate(broken);
    expect(result.widgets).toHaveLength(1);
    expect(result.widgets[0].w).toBeLessThanOrEqual(12);
    expect(result.widgets[0].h).toBeGreaterThanOrEqual(1);
    expect(boardFromTemplate(tpl({ widgets: undefined as never })).widgets).toEqual([]);
  });

  it('wählt als Vorgabe die neueste Vorlage mit `default_since`', () => {
    expect(pickDefault([])).toBeNull();
    expect(pickDefault([tpl({ id: 'a' })])).toBeNull();
    const list = [
      tpl({ id: 'alt', default_since: '2026-10-01T10:00:00Z' }),
      tpl({ id: 'ohne' }),
      tpl({ id: 'neu', default_since: '2026-10-30T10:00:00Z' })
    ];
    expect(pickDefault(list)?.id).toBe('neu');
    const state = stateFromDefault(tpl({ name: 'Start', widgets: board.widgets }));
    expect(state.boards).toHaveLength(1);
    expect(state.active).toBe(state.boards[0].id);
  });

  it('sucht in Name, Beschreibung und Besitzer und kennt eigene Vorlagen', () => {
    const list = [tpl({ id: '1', name: 'Vertrieb', share_level: 'owner' }), tpl({ id: '2', name: 'Technik', description: 'Server' }), tpl({ id: '3', name: 'X', owner_name: 'Anna', share_level: 'read' })];
    expect(filterTemplates(list, '').map((t) => t.id)).toEqual(['1', '2', '3']);
    expect(filterTemplates(list, 'server').map((t) => t.id)).toEqual(['2']);
    expect(filterTemplates(list, 'ANNA').map((t) => t.id)).toEqual(['3']);
    expect(list.map(ownTemplate)).toEqual([true, true, false]);
  });
});
