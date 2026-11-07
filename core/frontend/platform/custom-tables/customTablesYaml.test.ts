import { describe, expect, it } from 'vitest';
import type { CustomField } from '#core/api/customFields.ts';
import type { CustomTableInfo } from '#core/api/customTables.ts';
import { parseTablesYaml, toTablesYaml } from './customTablesYaml';

const table: CustomTableInfo = {
  id: '1', name: 't_fahrzeuge', slug: 'fahrzeuge', label_de: 'Fahrzeug', label_en: '', plural_de: 'Fahrzeuge', plural_en: '',
  label: 'Fahrzeug', plural: 'Fahrzeuge', icon: 'Wrench', prefix: 'FZ', title_field: 'x_kennzeichen', in_menu: true, position: 0,
  read_groups: ['*'], write_groups: ['Werkstatt'], records: 3
};
const field: CustomField = {
  id: 'f', table: 't_fahrzeuge', name: 'x_kennzeichen', label_de: 'Kennzeichen', label_en: '', kind: 'text', required: true,
  in_list: true, position: 0, options: {}
};

describe('Anpassungspaket der eigenen Tabellen', () => {
  it('geht hin und zurück - ohne Kennungen, Zahlen und Datensätze', () => {
    const text = toTablesYaml([table], [field], [], [{ list: 't_fahrzeuge', name: 'Alle', query: '', hidden: [] }]);
    expect(text).not.toContain('records');
    expect(text).not.toContain('slug');
    const result = parseTablesYaml(text);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.tables).toEqual([
      { name: 't_fahrzeuge', label_de: 'Fahrzeug', plural_de: 'Fahrzeuge', icon: 'Wrench', prefix: 'FZ', title_field: 'x_kennzeichen', read_groups: ['*'], write_groups: ['Werkstatt'], in_menu: true }
    ]);
    expect(result.fields.map((f) => f.name)).toEqual(['x_kennzeichen']);
    expect(result.views.map((v) => v.list)).toEqual(['t_fahrzeuge']);
  });

  it('weist ungültige Namen und fehlende Tabellen ab', () => {
    expect(parseTablesYaml('version: 1\nfields: []\n')).toMatchObject({ ok: false, key: 'customTables.yaml.noTables' });
    expect(parseTablesYaml('version: 1\nfields: []\ntables:\n  - name: "t_a;drop"\n')).toMatchObject({ ok: false, key: 'customTables.yaml.badTable' });
    expect(parseTablesYaml('version: 1\nfields: []\ntables:\n  - name: t_a\n    label_de: !!js/function x\n')).toMatchObject({ ok: false });
  });
});
