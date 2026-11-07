import { describe, expect, it } from 'vitest';
import { accessModeOf, groupsFor, recordTitle, tableHref, tableName, TABLE_NAME_PATTERN, PREFIX_PATTERN } from './customTables';

describe('tableName', () => {
  it('macht aus der Mehrzahl einen technischen Namen', () => {
    expect(tableName('Fahrzeuge')).toBe('t_fahrzeuge');
    expect(tableName('Geräte (alt)')).toBe('t_geraete_alt');
    expect(tableName('3D-Drucker')).toBe('t_d_drucker');
    expect(tableName('!!!')).toBe('');
    expect(tableName('a'.repeat(50)).length).toBeLessThanOrEqual(32);
  });

  it('passt zur Prüfung des Servers', () => {
    for (const label of ['Fahrzeuge', 'Geräte (alt)', 'Über uns', 'x  y']) expect(TABLE_NAME_PATTERN.test(tableName(label))).toBe(true);
    for (const bad of ['t_', 't_Auto', 't__a', 't_a__b', 't_1a', 't_a_', 'fahrzeuge', 't_a\n']) expect(TABLE_NAME_PATTERN.test(bad)).toBe(false);
  });
});

describe('Vorsilbe', () => {
  it('Großbuchstaben und Ziffern, vorn ein Buchstabe', () => {
    expect(PREFIX_PATTERN.test('FZ')).toBe(true);
    expect(PREFIX_PATTERN.test('K2')).toBe(true);
    for (const bad of ['fz', '1A', 'A-B', 'ABCDEFGHI', '']) expect(PREFIX_PATTERN.test(bad)).toBe(false);
  });
});

describe('Adressen', () => {
  it('führt nach /daten', () => {
    expect(tableHref({ slug: 'fahrzeuge' })).toBe('/daten/fahrzeuge');
    expect(tableHref({ slug: 'fahrzeuge' }, 'a b')).toBe('/daten/fahrzeuge/a%20b');
  });
});

describe('Rechte', () => {
  it('liest und schreibt die Merker wie der Server', () => {
    expect(accessModeOf(['*'])).toBe('all');
    expect(accessModeOf(['@admin'])).toBe('admin');
    expect(accessModeOf([])).toBe('admin');
    expect(accessModeOf(['Team'])).toBe('groups');
    expect(groupsFor('all', ['Team'])).toEqual(['*']);
    expect(groupsFor('groups', [])).toEqual(['@admin']);
    expect(groupsFor('groups', ['b', 'a', 'b'])).toEqual(['a', 'b']);
  });
});

describe('recordTitle', () => {
  it('nimmt den Titel, sonst die Nummer', () => {
    expect(recordTitle({ title: 'HH-AB 1', display_id: 'FZ1' })).toBe('HH-AB 1');
    expect(recordTitle({ title: '  ', display_id: 'FZ1' })).toBe('FZ1');
  });
});
