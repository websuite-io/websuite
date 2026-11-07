import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const mine = () => modules.contributions('projekte.project.timeline').map((c) => c.id);

/** Aus heißt aus (`projekte.gantt`): ohne die Erweiterung trägt niemand den Zeitplan bei - die Projekte zeigen nur Liste und Board. */
describe('projekte.gantt - aus heißt aus', () => {
  it('an: der Zeitplan steht am Projekt', () => {
    modules.setAvailable(['projekte', 'projekte.gantt']);
    expect(mine()).toEqual(['projekte.gantt']);
  });

  it('aus: kein Zeitplan, auch wenn die Projekte an sind', () => {
    modules.setAvailable(['projekte']);
    expect(mine()).toEqual([]);
    expect(modules.isAvailable('projekte.gantt')).toBe(false);
  });
});
