import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

const TYPES = ['dashboard.links.bookmarks'];
const mine = () => modules.widgets.map((w) => w.type).filter((type) => TYPES.includes(type));

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

/** Aus heißt aus (`dashboard.links`): ohne die Erweiterung stehen ihre Widgets nicht im Katalog. */
describe('dashboard.links - aus heißt aus', () => {
  it('an: die Widgets stehen im Katalog', () => {
    modules.setAvailable(['dashboard', 'dashboard.links']);
    expect(mine().sort()).toEqual([...TYPES].sort());
  });

  it('aus: kein Widget mehr, auch wenn das Dashboard an ist', () => {
    modules.setAvailable(['dashboard']);
    expect(mine()).toEqual([]);
    expect(modules.isAvailable('dashboard.links')).toBe(false);
  });
});
