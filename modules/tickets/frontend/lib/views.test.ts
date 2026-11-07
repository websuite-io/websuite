import { describe, expect, it } from 'vitest';
import { fromSearchParams, toSteps, type TableConfig } from '#core/design/data-table/dataTable.ts';
import { organizationFilter, organizationHref, viewHref, viewOf } from './views';

const params = (href: string) => new URL(href, 'http://x').searchParams;

describe('Ansichten der Liste', () => {
  it('Adresse und zurück', () => {
    expect(viewOf(params(viewHref('mine', 7, [])), '7')).toBe('mine');
    expect(viewOf(params(viewHref('mine', 7, [])), '8')).toBeNull();
    expect(viewOf(params(viewHref('unassigned', '', [])), '7')).toBe('unassigned');
    expect(viewOf(params(viewHref('group', 7, ['support', 'technik'])), '7')).toBe('group');
    expect(params(viewHref('group', 7, ['support', 'technik'])).getAll('warteschlange')).toEqual(['support', 'technik']);
  });

  it('mit weiteren Filtern ist es keine feste Ansicht', () => {
    expect(viewOf(params(`${viewHref('mine', 7, [])}&q=drucker`), '7')).toBeNull();
    expect(viewOf(params('/tickets?zugeteilt=7'), '7')).toBeNull();
  });
});

describe('Tickets einer Organisation', () => {
  const config = (organization: { id: string; name: string } | null): TableConfig => ({
    filters: [organizationFilter('Organisation', organization)],
    sortable: ['updated_at'],
    defaultSort: { column: 'updated_at', ascending: false },
    pageSize: 50
  });

  it('der Link der Karte im CRM filtert die Liste am Server', () => {
    const href = organizationHref('5f0c1b2a-0000-4000-8000-000000000001');
    expect(href).toBe('/tickets?organisation=5f0c1b2a-0000-4000-8000-000000000001');
    const state = fromSearchParams(params(href), config(null));
    expect(toSteps(state, config(null))).toContainEqual({
      op: 'eq',
      column: 'organization_id',
      value: '5f0c1b2a-0000-4000-8000-000000000001'
    });
  });

  it('kodiert die Kennung und bleibt in der App', () => {
    expect(organizationHref('a&b=c#x')).toBe('/tickets?organisation=a%26b%3Dc%23x');
    expect(params(organizationHref('a&b=c#x')).get('organisation')).toBe('a&b=c#x');
    expect(organizationHref('//evil.example')).toBe('/tickets?organisation=%2F%2Fevil.example');
    expect(organizationHref('  ')).toBe('/tickets');
  });

  it('ist ein Chip mit dem Namen der Organisation, nicht im Menü', () => {
    const def = organizationFilter('Organisation', { id: 'o1', name: 'Muster GmbH' });
    expect(def.chip).toBe(true);
    expect(def.kind === 'select' && def.options).toEqual([{ value: 'o1', label: 'Muster GmbH' }]);
  });

  it('ist keine feste Ansicht', () => {
    expect(viewOf(params(`${viewHref('mine', 7, [])}&organisation=o1`), '7')).toBeNull();
  });
});
