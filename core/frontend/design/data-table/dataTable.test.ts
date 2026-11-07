import { describe, expect, it } from 'vitest';
import {
  activeChips,
  activeCount,
  emptyState,
  fromSearchParams,
  memoryQuery,
  toSearchParams,
  toSteps,
  withFilter,
  withoutMenuFilters,
  type TableConfig
} from './dataTable';

const config: TableConfig = {
  filters: [
    { kind: 'choice', key: 'status', label: 'Status', column: 'status', options: [
      { value: 'lead', label: 'Lead' },
      { value: 'kunde', label: 'Kunde' }
    ] },
    { kind: 'select', key: 'an', label: 'Zugeteilt', column: 'assigned_to_id', options: [], nullValue: 'none' },
    { kind: 'date', key: 'kontakt', label: 'Kontaktiert', column: 'last_contacted_at' },
    { kind: 'number', key: 'preis', label: 'Preis', column: 'data.Preis (Netto)' },
    { kind: 'empty', key: 'tel', label: 'Telefon', column: 'phone_number' },
    { kind: 'text', key: 'ort', label: 'Ort', column: 'city' },
    { kind: 'boolean', key: 'aktiv', label: 'Aktiv', column: 'active' }
  ],
  sortable: ['updated_at', 'name', 'data.Preis (Netto)'],
  defaultSort: { column: 'updated_at', ascending: false },
  pageSize: 2
};

describe('Adresse', () => {
  it('hin und zurück ergibt denselben Zustand', () => {
    let state = emptyState(config);
    state = withFilter(state, 'status', ['lead', 'kunde']);
    state = withFilter(state, 'kontakt', { from: '2026-01-01', to: '' });
    state = withFilter(state, 'preis', { from: '', to: '500' });
    state = { ...state, q: 'Müller', sort: { column: 'data.Preis (Netto)', ascending: true }, page: 2 };
    const back = fromSearchParams(toSearchParams(state, config), config);
    expect(back).toEqual(state);
  });

  it('unbekannte Optionen und Sortierspalten fallen weg', () => {
    const state = fromSearchParams(new URLSearchParams('status=erfunden&sort=passwort.asc&seite=-3'), config);
    expect(state.filters).toEqual({});
    expect(state.sort).toEqual(config.defaultSort);
    expect(state.page).toBe(0);
  });

  it('ein leerer Filter verschwindet und setzt die Seite zurück', () => {
    const state = withFilter({ ...emptyState(config), page: 3 }, 'status', []);
    expect(state.filters).toEqual({});
    expect(state.page).toBe(0);
    expect(activeCount(withFilter(state, 'ort', 'Berlin'))).toBe(1);
  });
});

describe('Schritte für den Server', () => {
  it('jede Filterart kommt an', () => {
    let state = emptyState(config);
    state = withFilter(state, 'status', ['kunde']);
    state = withFilter(state, 'an', 'none');
    state = withFilter(state, 'kontakt', { from: '2026-01-01', to: '2026-01-31' });
    state = withFilter(state, 'preis', { from: '100', to: '' });
    state = withFilter(state, 'tel', 'filled');
    state = withFilter(state, 'ort', 'ber');
    state = withFilter(state, 'aktiv', 'false');
    expect(toSteps({ ...state, q: ' x ', page: 1 }, config)).toEqual([
      { op: 'search', value: 'x' },
      { op: 'in', column: 'status', value: ['kunde'] },
      { op: 'eq', column: 'assigned_to_id', value: null },
      { op: 'gte', column: 'last_contacted_at', value: '2026-01-01' },
      { op: 'lte', column: 'last_contacted_at', value: '2026-01-31T23:59:59.999' },
      { op: 'gte', column: 'data.Preis (Netto)', value: '100' },
      { op: 'neq', column: 'phone_number', value: null },
      { op: 'ilike', column: 'city', value: 'ber' },
      { op: 'eq', column: 'active', value: false },
      { op: 'order', column: 'updated_at', ascending: false },
      { op: 'range', from: 2, to: 3 }
    ]);
  });
});

describe('im Browser', () => {
  const rows = [
    { name: 'A', status: 'lead', city: 'Berlin', preis: 300 },
    { name: 'B', status: 'kunde', city: 'Köln', preis: null },
    { name: 'C', status: 'kunde', city: 'Bernau', preis: 1200 }
  ];
  const local: TableConfig = {
    ...config,
    filters: [
      config.filters[0],
      { kind: 'number', key: 'preis', label: 'Preis', column: 'preis' },
      { kind: 'text', key: 'ort', label: 'Ort', column: 'city' }
    ],
    sortable: ['name', 'preis'],
    defaultSort: { column: 'name', ascending: true }
  };
  const get = (row: (typeof rows)[number], column: string) => row[column as keyof typeof row];
  const text = (row: (typeof rows)[number]) => Object.values(row).join(' ');

  it('filtert, sucht, sortiert und blättert', () => {
    const state = withFilter(emptyState(local), 'ort', 'ber');
    expect(memoryQuery(rows, state, local, get, text)).toEqual({ rows: [rows[0], rows[2]], total: 2 });
    const kunden = withFilter(emptyState(local), 'status', ['kunde']);
    expect(memoryQuery(rows, { ...kunden, q: 'köln' }, local, get, text).rows).toEqual([rows[1]]);
    expect(memoryQuery(rows, withFilter(emptyState(local), 'preis', { from: '500', to: '' }), local, get, text).rows).toEqual([rows[2]]);
  });

  it('Leeres steht beim Sortieren immer am Ende', () => {
    const down = { ...emptyState(local), sort: { column: 'preis', ascending: false }, page: 0 };
    const big = { ...local, pageSize: 10 };
    expect(memoryQuery(rows, down, big, get, text).rows.map((r) => r.name)).toEqual(['C', 'A', 'B']);
    const up = { ...down, sort: { column: 'preis', ascending: true } };
    expect(memoryQuery(rows, up, big, get, text).rows.map((r) => r.name)).toEqual(['A', 'C', 'B']);
  });
});

describe('Filter als Chip', () => {
  const withChip: TableConfig = {
    ...config,
    filters: [
      ...config.filters,
      { kind: 'select', key: 'organisation', label: 'Organisation', column: 'organization_id', chip: true,
        options: [{ value: 'org-1', label: 'Muster GmbH' }] }
    ]
  };

  it('kommt aus der Adresse, geht an den Server und zurück in die Adresse', () => {
    const state = fromSearchParams(new URLSearchParams('organisation=org-1&status=lead'), withChip);
    expect(state.filters.organisation).toBe('org-1');
    expect(toSteps(state, withChip)).toContainEqual({ op: 'eq', column: 'organization_id', value: 'org-1' });
    expect(toSearchParams(state, withChip).get('organisation')).toBe('org-1');
  });

  it('zeigt den Namen der Option, sonst den Wert', () => {
    const state = withFilter(emptyState(withChip), 'organisation', 'org-1');
    expect(activeChips(state, withChip).map((c) => [c.def.key, c.label])).toEqual([['organisation', 'Muster GmbH']]);
    const unknown = withFilter(emptyState(withChip), 'organisation', 'org-2');
    expect(activeChips(unknown, withChip)[0].label).toBe('org-2');
    expect(activeChips(emptyState(withChip), withChip)).toEqual([]);
  });

  it('zählt nicht im Menü und bleibt beim Zurücksetzen des Menüs', () => {
    let state = withFilter(emptyState(withChip), 'organisation', 'org-1');
    state = withFilter(state, 'status', ['lead']);
    expect(activeCount(state)).toBe(2);
    expect(activeCount(state, withChip)).toBe(1);
    expect(withoutMenuFilters(state, withChip).filters).toEqual({ organisation: 'org-1' });
  });

  it('Entfernen nimmt ihn aus der Adresse', () => {
    const state = withFilter(withFilter(emptyState(withChip), 'organisation', 'org-1'), 'organisation', undefined);
    expect(toSearchParams(state, withChip).has('organisation')).toBe(false);
    expect(toSteps(state, withChip).some((s) => 'column' in s && s.column === 'organization_id')).toBe(false);
  });
});
