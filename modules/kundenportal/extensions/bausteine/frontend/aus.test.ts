import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';

// Die Seitenleiste fragt den Server, ob es Fragen gibt - hier ohne Netz: es gibt welche.
vi.mock('./api', () => ({ loadQuestionsList: () => Promise.resolve([{ id: 'a', state: 'waiting' }]) }));

const { register } = await import('./extension');
const { nav } = await import('./nav.svelte');

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const PLACES = ['kundenportal.portal.top', 'kundenportal.help', 'projekte.bausteine.asset', 'projekte.bausteine.asset.state'];
const mine = () => PLACES.flatMap((place) => modules.contributions(place).map((c) => `${place}:${c.id}`));

/** Aus heißt aus (`kundenportal.bausteine`): ohne die Erweiterung keine Karte, kein Knopf und kein Punkt am Baustein, kein Eintrag. */
describe('kundenportal.bausteine - aus heißt aus', () => {
  it('an: Karte, Freigabe am Baustein und „Fragen für Sie“, sobald es Fragen gibt', async () => {
    modules.setAvailable(['crm', 'tickets', 'projekte', 'kundenportal', 'kundenportal.bausteine']);
    expect(mine()).toEqual(PLACES.map((place) => `${place}:kundenportal.bausteine`));
    modules.sideGroups('kundenportal');
    await vi.waitFor(() => expect(nav.has).toBe(true));
    const items = modules.sideGroups('kundenportal').flatMap((g) => g.items);
    expect(items.map((i) => [i.href, i.count])).toEqual([['/kundenportal/fragen', 1]]);
  });

  it('aus: nichts davon, auch wenn Portal und Projekte an sind', () => {
    modules.setAvailable(['crm', 'tickets', 'projekte', 'kundenportal']);
    expect(mine()).toEqual([]);
    expect(modules.sideGroups('kundenportal')).toEqual([]);
    expect(modules.isAvailable('kundenportal.bausteine')).toBe(false);
  });
});
