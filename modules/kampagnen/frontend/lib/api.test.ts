import { beforeEach, describe, expect, it, vi } from 'vitest';

/**
 * Die Herkunft einer Organisation (seit CRM 0.7 hängt sie an ihr): eine Abfrage über `/api/db`,
 * hier durch ein Doppel ersetzt, das die Abfragen mitschreibt.
 */
const calls: { table: string; steps: unknown[][] }[] = [];
let answers: Record<string, unknown[]> = {};

vi.mock('#core/api/db.ts', () => ({
  db: {
    from(table: string) {
      const call = { table, steps: [] as unknown[][] };
      calls.push(call);
      const builder = {
        select: (...args: unknown[]) => (call.steps.push(['select', ...args]), builder),
        eq: (...args: unknown[]) => (call.steps.push(['eq', ...args]), builder),
        in: (...args: unknown[]) => (call.steps.push(['in', ...args]), builder),
        order: (...args: unknown[]) => (call.steps.push(['order', ...args]), builder),
        then: (resolve: (value: unknown) => unknown) => resolve({ data: answers[table] ?? [], error: null })
      };
      return builder;
    }
  }
}));

import { loadOrganizationAttributions } from './api';

beforeEach(() => {
  calls.length = 0;
  answers = {};
});

describe('loadOrganizationAttributions', () => {
  it('holt die Einsendungen der Organisation direkt - ohne Umweg über ihre Leads', async () => {
    answers = { kampagnen_attributions: [{ id: 'a1' }] };
    expect(await loadOrganizationAttributions('o1')).toEqual([{ id: 'a1' }]);
    expect(calls.map((c) => c.table)).toEqual(['kampagnen_attributions']);
    expect(calls[0].steps).toContainEqual(['eq', 'organization_id', 'o1']);
    expect(calls[0].steps).toContainEqual(['order', 'created_at']);
  });

  it('gibt ohne Einsendungen eine leere Liste', async () => {
    expect(await loadOrganizationAttributions('o2')).toEqual([]);
  });
});
