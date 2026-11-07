import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const PLACES = ['crm.organization', 'projekte.milestone', 'projekte.milestones.add', 'projekte.template.milestone', 'projekte.template.items'];
const mine = () => PLACES.flatMap((place) => modules.contributions(place).map((c) => `${place}:${c.id}`));

/** Aus heißt aus (`projekte.bausteine`): ohne die Erweiterung keine Karten, keine Hinweise, kein Eintrag in der Seitenleiste. */
describe('projekte.bausteine - aus heißt aus', () => {
  it('an: Karten, Hinweise und die Seite', () => {
    modules.setAvailable(['crm', 'projekte', 'projekte.bausteine']);
    expect(mine()).toEqual(PLACES.map((place) => `${place}:projekte.bausteine`));
    expect(modules.sideGroups('projekte').flatMap((g) => g.items.map((i) => i.href))).toEqual(['/projekte/bausteine']);
  });

  it('aus: nichts davon, auch wenn die Projekte an sind', () => {
    modules.setAvailable(['crm', 'projekte']);
    expect(mine()).toEqual([]);
    expect(modules.sideGroups('projekte')).toEqual([]);
    expect(modules.isAvailable('projekte.bausteine')).toBe(false);
  });
});
