import { describe, expect, it } from 'vitest';
import {
  NAME_PATTERN,
  backlinkTitle,
  backlinksHidden,
  customFieldColumns,
  customFieldFilters,
  customPayload,
  customValues,
  hiddenCustomColumns,
  missingRequired,
  recordLabel,
  rowHref,
  toPayload,
  withCustomFields,
  type BacklinkGroup,
  type CustomField
} from './customFields';
import { filterSteps, fromSearchParams, toSteps, type TableConfig } from '#core/design/data-table/dataTable.ts';

const field = (over: Partial<CustomField>): CustomField => ({
  id: over.name ?? 'x',
  table: 't',
  name: 'x_feld',
  label_de: 'Feld',
  label_en: 'Field',
  kind: 'text',
  required: false,
  in_list: false,
  position: 0,
  options: {},
  ...over
});

const FIELDS = [
  field({ name: 'x_kunde', in_list: true }),
  field({ name: 'x_menge', kind: 'number' }),
  field({ name: 'x_faellig', kind: 'date' }),
  field({ name: 'x_stufe', kind: 'choice', options: { choices: [{ value: 'a', label_de: 'A', label_en: '' }] } }),
  field({ name: 'x_eilt', kind: 'boolean' }),
  field({ name: 'x_notiz', kind: 'longtext' }),
  field({ name: 'x_vorher', kind: 'reference', options: { target: 't' } })
];

describe('Namen', () => {
  it('lässt nur x_ und a-z0-9_ durch, kein __', () => {
    expect(NAME_PATTERN.test('x_kunde_nr')).toBe(true);
    for (const bad of ['kunde', 'x_', 'x_Kunde', 'x__a', 'x_a__b', 'x_a-b', 'x_ä', `x_${'a'.repeat(39)}`]) {
      expect(NAME_PATTERN.test(bad), bad).toBe(false);
    }
  });
});

describe('Datentabelle', () => {
  const base: TableConfig = { filters: [], sortable: ['name'], defaultSort: { column: 'name', ascending: true }, pageSize: 50 };
  const config = withCustomFields(base, FIELDS, 'de', { yes: 'Ja', no: 'Nein' });

  it('Spalten heißen wie das Feld, ausgeblendet ohne „in Liste“', () => {
    expect(customFieldColumns(FIELDS, 'en')[0]).toEqual({ id: 'x_kunde', label: 'Field', sort: 'x_kunde' });
    expect(customFieldColumns(FIELDS, 'de').find((c) => c.id === 'x_notiz')?.sort).toBeUndefined();
    expect(hiddenCustomColumns(FIELDS)).not.toContain('x_kunde');
    expect(hiddenCustomColumns(FIELDS)).toContain('x_menge');
  });

  it('sortieren und filtern nach Zusatzfeldern', () => {
    expect(config.sortable).toContain('x_menge');
    expect(config.sortable).not.toContain('x_notiz');
    const state = fromSearchParams(new URLSearchParams('x_menge=2..5&x_eilt=true&sort=x_menge.desc&x_stufe=a'), config);
    expect(state.sort).toEqual({ column: 'x_menge', ascending: false });
    const steps = toSteps(state, config);
    expect(steps).toContainEqual({ op: 'gte', column: 'x_menge', value: '2' });
    expect(steps).toContainEqual({ op: 'lte', column: 'x_menge', value: '5' });
    expect(steps).toContainEqual({ op: 'eq', column: 'x_eilt', value: 'true' });
    expect(steps).toContainEqual({ op: 'in', column: 'x_stufe', value: ['a'] });
  });

  it('Datum bis zum Ende des Tages, Verweis leer/gefüllt', () => {
    const date = customFieldFilters(FIELDS, 'de', { yes: 'J', no: 'N' }).find((f) => f.key === 'x_faellig')!;
    expect(filterSteps(date, { from: '', to: '2026-10-26' })).toEqual([{ op: 'lte', column: 'x_faellig', value: '2026-10-26T23:59:59.999' }]);
    const ref = customFieldFilters(FIELDS, 'de', { yes: 'J', no: 'N' }).find((f) => f.key === 'x_vorher')!;
    expect(filterSteps(ref, 'empty')).toEqual([{ op: 'eq', column: 'x_vorher', value: null }]);
  });

  it('ohne Felder bleibt die Beschreibung, wie sie ist', () => {
    expect(withCustomFields(base, [], 'de', { yes: '', no: '' })).toBe(base);
  });
});

describe('Formular', () => {
  it('Zahl als Zahl, leer als null, Ja/Nein immer', () => {
    expect(toPayload(FIELDS, { x_menge: '2,5', x_kunde: '  ', x_eilt: undefined, x_faellig: '2026-10-26' })).toEqual({
      x_menge: 2.5,
      x_kunde: null,
      x_eilt: false,
      x_faellig: '2026-10-26'
    });
  });

  it('Pflichtfelder ohne Wert', () => {
    const fields = [field({ name: 'x_a', required: true }), field({ name: 'x_b', kind: 'boolean', required: true })];
    expect(missingRequired(fields, { x_a: ' ' }).map((f) => f.name)).toEqual(['x_a']);
  });

  it('Name eines Datensatzes aus seinen Spalten', () => {
    expect(recordLabel({ first_name: 'Ada', last_name: 'Lovelace' }, ['first_name', 'last_name'])).toBe('Ada Lovelace');
    expect(recordLabel({ id: 'u1', display_id: 'O7' }, ['name'])).toBe('O7');
  });
});

describe('Formulare der Module', () => {
  it('schickt nur geänderte Zusatzfelder - leer wird null', () => {
    const row = { id: 'a', title: 'T', x_kunde: 'K-1', x_menge: 3, x_frei: true, x_alt: 'weg' };
    const draft = { ...customValues(row), x_kunde: '  K-2 ', x_menge: 3, x_frei: true, x_neu: '' };
    expect(customPayload(draft, row)).toEqual({ x_kunde: 'K-2' });
    expect(customPayload({ x_kunde: '' }, row)).toEqual({ x_kunde: null });
    // Beim Anlegen ist alles neu, Leeres bleibt weg.
    expect(customPayload({ x_kunde: 'K', x_leer: '', title: 'nicht' })).toEqual({ x_kunde: 'K' });
  });

  it('customValues nimmt nur x_-Spalten', () => {
    expect(customValues({ id: 'a', x_a: 1, xa: 2 })).toEqual({ x_a: 1 });
    expect(customValues(null)).toEqual({});
  });
});

describe('Verweise als Link', () => {
  it('setzt die Kennung in die gemeldete Adresse', () => {
    expect(rowHref('/crm/organisation/{id}', 'abc-1')).toBe('/crm/organisation/abc-1');
    expect(rowHref('/leistungen/produkte?produkt={id}', 'a b')).toBe('/leistungen/produkte?produkt=a%20b');
  });

  it('nur Pfade dieser App - sonst kein Link', () => {
    expect(rowHref('', 'abc')).toBeUndefined();
    expect(rowHref('/x/{id}', '')).toBeUndefined();
    expect(rowHref('//evil.example/{id}', 'a')).toBeUndefined();
    expect(rowHref('https://evil.example/{id}', 'a')).toBeUndefined();
    expect(rowHref('/x/{id}', '/../\\evil')).toBe('/x/%2F..%2F%5Cevil');
  });
});

describe('Regeln im Formular', () => {
  const DONE = { match: 'all' as const, items: [{ field: 'status', op: 'eq' as const, value: 'done' }] };
  const base = { table: 't', label_en: '', in_list: false, position: 0, options: {} };
  const table = {
    columns: [{ name: 'status', label: 'x', kind: 'choice' as const }],
    fields: [
      { ...base, id: '1', name: 'x_grund', label_de: 'Grund', kind: 'text' as const, required: false, rules: { required_if: DONE } },
      { ...base, id: '2', name: 'x_notiz', label_de: 'Notiz', kind: 'text' as const, required: true, rules: { visible_if: DONE } },
      { ...base, id: '3', name: 'x_menge', label_de: 'Menge', kind: 'number' as const, required: false },
      { ...base, id: '4', name: 'x_doppelt', label_de: 'Doppelt', kind: 'number' as const, required: false, rules: { formula: 'x_menge * 2' } }
    ]
  };

  it('sichtbar und Pflicht folgen dem Status', async () => {
    const { fieldStates } = await import('./customFields');
    const open = fieldStates(table, { status: 'open', x_menge: '4' });
    expect([open.x_grund.required, open.x_notiz.visible, open.x_notiz.required]).toEqual([false, false, false]);
    expect(open.x_doppelt).toMatchObject({ computed: true, value: 8, required: false });
    const done = fieldStates(table, { status: 'done' });
    expect([done.x_grund.required, done.x_grund.conditional, done.x_notiz.visible, done.x_notiz.required]).toEqual([
      true,
      true,
      true,
      true
    ]);
    expect(done.x_doppelt.value).toBeNull();
  });
});

describe('Rückverweise', () => {
  const group = (over: Partial<BacklinkGroup>): BacklinkGroup => ({
    table: 't_fahrzeuge',
    label: 'Fahrzeuge',
    custom: true,
    row_href: '/daten/fahrzeuge/{id}',
    field: { name: 'x_halter', label_de: 'Halter', label_en: 'Owner' },
    total: 1,
    rows: [{ id: 'a', label: 'HH-AB 1', display_id: 'FZ1' }],
    ...over
  });
  const translate = (key: string) => `[${key}]`;

  it('nennt Tabelle und Feld - eine eigene Tabelle mit ihrem Namen, sonst über t()', () => {
    expect(backlinkTitle(group({}), 'de', translate)).toBe('Fahrzeuge · Halter');
    expect(backlinkTitle(group({}), 'en', translate)).toBe('Fahrzeuge · Owner');
    expect(backlinkTitle(group({ custom: false, label: 'leistungen.title' }), 'de', translate)).toBe('[leistungen.title] · Halter');
  });

  it('zählt, was über der Grenze liegt', () => {
    expect(backlinksHidden(group({ total: 1 }))).toBe(0);
    expect(backlinksHidden(group({ total: 25 }))).toBe(24);
    expect(backlinksHidden({ total: 0, rows: [] })).toBe(0);
  });
});
