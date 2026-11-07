import { describe, expect, it } from 'vitest';
import { fromSearchParams, toSteps } from '#core/design/data-table/dataTable.ts';
import { buildOrganizationTableConfig, expandStatusAlias, OPEN_ALIAS, SAVED_VIEWS, savedViewOf } from './organizationQuery';
import { OPEN_STATUSES } from './status';

const tr = (key: string) => key;
const team = new Map([[7, { id: 7, username: 'anna', first_name: 'Anna', last_name: 'Muster' }]]);
const config = buildOrganizationTableConfig(team, tr, [
  { key: 'branche_x', label: 'x.label', column: 'industry' },
  { key: 'nur_spalte', label: 'y.label', column: 'city', filter: 'none' },
  {
    key: 'portal',
    label: 'z.label',
    column: 'attributes.kundenportal.portal',
    options: [
      { value: 'registered', label: 'z.registered' },
      { value: 'invited', label: 'z.invited' }
    ]
  }
]);

describe('Liste der Organisationen', () => {
  it('filtert Status, zuständig und zuletzt kontaktiert am Server', () => {
    const state = fromSearchParams(new URLSearchParams('status=kunde&status=lead&an=7&kontakt=2026-10-01..'), config);
    expect(toSteps(state, config)).toEqual(
      expect.arrayContaining([
        { op: 'in', column: 'status', value: ['kunde', 'lead'] },
        { op: 'eq', column: 'assigned_to_id', value: '7' },
        { op: 'gte', column: 'last_contacted_at', value: '2026-10-01' }
      ])
    );
  });

  it('„niemandem“ heißt: zuständig ist leer', () => {
    const state = fromSearchParams(new URLSearchParams('an=none'), config);
    expect(toSteps(state, config)).toContainEqual({ op: 'eq', column: 'assigned_to_id', value: null });
  });

  it('nimmt Felder anderer Module als Filter, außer mit filter: none', () => {
    const keys = config.filters.map((f) => f.key);
    expect(keys).toContain('branche_x');
    expect(keys).not.toContain('nur_spalte');
  });

  it('Felder mit festen Werten filtern als Auswahl', () => {
    const state = fromSearchParams(new URLSearchParams('portal=registered&portal=quatsch'), config);
    expect(toSteps(state, config)).toContainEqual({ op: 'in', column: 'attributes.kundenportal.portal', value: ['registered'] });
    expect(config.filters.find((f) => f.key === 'portal')).toMatchObject({ kind: 'choice' });
  });

  it('sortiert nur nach Spalten der Organisation', () => {
    expect(fromSearchParams(new URLSearchParams('sort=name.asc'), config).sort).toEqual({ column: 'name', ascending: true });
    expect(fromSearchParams(new URLSearchParams('sort=title.asc'), config).sort).toEqual(config.defaultSort);
  });
});

describe('Gespeicherte Filter', () => {
  it('schreibt status=offen aus und behält den Rest', () => {
    const expanded = new URLSearchParams(expandStatusAlias(new URLSearchParams(`q=acme&status=${OPEN_ALIAS}`)) ?? '');
    expect(expanded.get('q')).toBe('acme');
    expect(expanded.getAll('status')).toEqual([...OPEN_STATUSES]);
    expect(expandStatusAlias(new URLSearchParams('status=kunde'))).toBeNull();
  });

  it('ausgeschrieben liest die Tabelle genau die offenen Status', () => {
    const state = fromSearchParams(new URLSearchParams(expandStatusAlias(new URLSearchParams('status=offen')) ?? ''), config);
    expect(state.filters.status).toEqual([...OPEN_STATUSES]);
  });

  it('erkennt Leads und Kunden, auch mit weiteren Filtern', () => {
    expect(savedViewOf(new URLSearchParams('status=offen'))).toBe('leads');
    expect(savedViewOf(new URLSearchParams(OPEN_STATUSES.map((s) => `status=${s}`).join('&') + '&an=7'))).toBe('leads');
    expect(savedViewOf(new URLSearchParams('status=kunde'))).toBe('kunden');
    expect(savedViewOf(new URLSearchParams('status=kunde&status=lead'))).toBeNull();
    expect(savedViewOf(new URLSearchParams(''))).toBeNull();
  });

  it('die Einträge der Seitenleiste führen auf die Liste', () => {
    for (const view of SAVED_VIEWS) {
      const url = new URL(view.href, 'http://x');
      expect(url.pathname).toBe('/crm');
      expect(savedViewOf(url.searchParams)).toBe(view.id);
    }
  });
});
