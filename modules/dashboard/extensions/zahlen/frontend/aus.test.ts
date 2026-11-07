import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

const TYPES = ['dashboard.zahlen.kpi', 'dashboard.zahlen.chart', 'dashboard.zahlen.activity'];
const mine = () => modules.widgets.map((w) => w.type).filter((type) => TYPES.includes(type));

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

/** Aus heißt aus (`dashboard.zahlen`): ohne die Erweiterung stehen ihre Widgets nicht im Katalog. */
describe('dashboard.zahlen - aus heißt aus', () => {
  it('an: die Widgets stehen im Katalog, ohne „Beispieldaten“', () => {
    modules.setAvailable(['dashboard', 'dashboard.zahlen']);
    expect(mine().sort()).toEqual([...TYPES].sort());
    expect(modules.widgets.filter((w) => TYPES.includes(w.type)).some((w) => w.sample)).toBe(false);
  });

  it('aus: kein Widget mehr, auch wenn das Dashboard an ist', () => {
    modules.setAvailable(['dashboard']);
    expect(mine()).toEqual([]);
    expect(modules.isAvailable('dashboard.zahlen')).toBe(false);
  });
});
