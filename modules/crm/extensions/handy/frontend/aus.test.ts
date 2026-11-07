import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { modules } from '#core/shell/registry.svelte.ts';
import { register } from './extension';

beforeAll(() => register());
afterEach(() => modules.setAvailable(null));

const items = () => modules.sideGroups('crm').flatMap((g) => g.items.map((i) => i.href));

/**
 * Aus heißt aus (`crm.handy`): ohne die Erweiterung steht die Handy-Liste nicht in der Seitenleiste des
 * CRM, und `/crm/handy` gehört weiter ihr - die Hülle zeigt dort „ausgeschaltet“ statt der Seite
 * (`Shell.svelte`, `activeExtension` und `isAvailable`). Die Erweiterung hat kein Backend.
 */
describe('crm.handy - aus heißt aus', () => {
  it('an: Eintrag in der Seitenleiste, die Seite gehört der Erweiterung', () => {
    modules.setAvailable(['crm', 'crm.handy']);
    expect(items()).toContain('/crm/handy');
    expect(modules.activeExtension('/crm/handy')?.id).toBe('crm.handy');
    expect(modules.isAvailable('crm.handy')).toBe(true);
  });

  it('aus: kein Eintrag, die Seite ist gesperrt, auch wenn das CRM an ist', () => {
    modules.setAvailable(['crm']);
    expect(items()).not.toContain('/crm/handy');
    expect(modules.activeExtension('/crm/handy')?.id).toBe('crm.handy');
    expect(modules.isAvailable('crm.handy')).toBe(false);
  });
});
