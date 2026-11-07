import { describe, expect, it } from 'vitest';
import { exportQuery, missingRequired, type ImportField } from './imports';
import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';

describe('Import', () => {
  const fields: ImportField[] = [
    { key: 'name', label: 'x.name', required: true },
    { key: 'city', label: 'x.city', required: false }
  ];

  it('meldet Pflichtfelder ohne Spalte', () => {
    expect(missingRequired(fields, { '0': 'city' }).map((f) => f.key)).toEqual(['name']);
    expect(missingRequired(fields, { '2': 'name' })).toEqual([]);
  });
});

describe('Export einer Liste', () => {
  it('nimmt Suche, Filter und Sortierung mit, aber nicht das Blättern', () => {
    const config: TableConfig = {
      filters: [{ key: 'status', label: 'Status', kind: 'choice', column: 'status', options: [] }],
      defaultSort: { column: 'name', ascending: true },
      pageSize: 50
    } as unknown as TableConfig;
    const state: TableState = { q: 'acme', filters: { status: ['kunde', 'lead'] }, sort: { column: 'name', ascending: false }, page: 3 };
    const query = new URLSearchParams(exportQuery('crm_organizations', state, config));
    expect(query.get('q')).toBe('acme');
    expect(query.get('status')).toBe('in.(kunde,lead)');
    expect(query.get('order')).toBe('name.desc');
    expect(query.has('offset')).toBe(false);
    expect(query.has('limit')).toBe(false);
  });
});
