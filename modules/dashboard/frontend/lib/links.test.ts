import { describe, expect, it } from 'vitest';
import { adoptLinks } from './links';
import type { DashboardState } from './layout';

const state = (): DashboardState => ({
  version: 1,
  active: 'b1',
  boards: [
    {
      id: 'b1',
      name: 'Start',
      widgets: [
        { id: 'w1', type: 'dashboard.clock', w: 4, h: 2 },
        { id: 'w2', type: 'dashboard.link', w: 2, h: 1, config: { title: 'Wiki', url: 'https://wiki.example', description: 'Doku' } },
        { id: 'w3', type: 'dashboard.link', w: 2, h: 1, config: { url: '/settings' } }
      ]
    },
    { id: 'b2', name: 'Zwei', widgets: [{ id: 'w4', type: 'dashboard.link', w: 2, h: 1, config: { url: 'https://wiki.example' } }] }
  ]
});

describe('adoptLinks', () => {
  it('macht Webadressen zu Links und App-Kacheln an derselben Stelle', async () => {
    const created: unknown[] = [];
    const next = await adoptLinks(state(), async (link) => {
      created.push(link);
      return 'link.abc';
    });
    expect(created).toEqual([{ label: 'Wiki', url: 'https://wiki.example', description: 'Doku' }]);
    expect(next?.boards[0].widgets[1]).toEqual({ id: 'w2', type: 'dashboard.app', w: 2, h: 1, config: { app: 'link.abc' } });
    // Dieselbe Adresse auf einer anderen Seite: derselbe Link, nicht zweimal angelegt.
    expect(next?.boards[1].widgets[0].config).toEqual({ app: 'link.abc' });
    // Interne Pfade bleiben Link-Kacheln, alles andere bleibt, wie es ist.
    expect(next?.boards[0].widgets[2].type).toBe('dashboard.link');
    expect(next?.boards[0].widgets[0]).toEqual({ id: 'w1', type: 'dashboard.clock', w: 4, h: 2 });
  });

  it('nutzt Links, die es schon gibt', async () => {
    let calls = 0;
    const next = await adoptLinks(state(), async () => `link.${++calls}`, new Map([['https://wiki.example', 'link.alt']]));
    expect(calls).toBe(0);
    expect(next?.boards[0].widgets[1].config).toEqual({ app: 'link.alt' });
  });

  it('ohne alte Link-Kacheln: nichts zu tun', async () => {
    const leer: DashboardState = { version: 1, active: 'b1', boards: [{ id: 'b1', name: 'S', widgets: [] }] };
    expect(await adoptLinks(leer, async () => 'x')).toBeNull();
  });
});
