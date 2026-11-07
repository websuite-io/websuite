import { describe, expect, it } from 'vitest';
import type { CustomField } from '#core/api/customFields.ts';
import { parseYaml, toYaml, YAML_MAX_BYTES } from './customFieldsYaml';
import { fieldName, slug } from './slug';

const FIELDS: CustomField[] = [
  {
    id: '1', table: 'crm_organizations', name: 'x_kundennummer', label_de: 'Kundennummer', label_en: 'Customer number',
    kind: 'text', required: true, in_list: true, position: 0, options: { max_length: 20 }
  },
  {
    id: '2', table: 'crm_organizations', name: 'x_stufe', label_de: 'Stufe', label_en: '', kind: 'choice',
    required: false, in_list: false, position: 1,
    options: { choices: [{ value: 'gold', label_de: 'Gold', label_en: 'Gold' }] }
  }
];

describe('Anpassungspaket', () => {
  it('Rundlauf ohne Kennung und Reihenfolge', () => {
    const text = toYaml(FIELDS);
    expect(text).toContain('version: 1');
    expect(text).not.toContain('id:');
    const result = parseYaml(text);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.fields).toEqual(FIELDS.map(({ id: _i, position: _p, ...rest }) => rest));
  });

  it('nimmt nur, was eine Definition tragen darf', () => {
    const result = parseYaml('fields:\n  - {table: t, name: x_a, kind: text, label_de: A, id: boese, values: [1]}\n');
    expect(result.ok && Object.keys(result.fields[0]).sort()).toEqual(
      ['in_list', 'kind', 'label_de', 'label_en', 'name', 'options', 'required', 'table']
    );
  });

  it.each([
    ['kein: yaml: [', 'customFields.yaml.syntax'],
    ['version: 2\nfields: []', 'customFields.yaml.version'],
    ['fields: nein', 'customFields.yaml.noFields'],
    ['fields:\n  - 1', 'customFields.yaml.notObject'],
    ['fields:\n  - {table: t, name: X_A, kind: text}', 'customFields.yaml.badName'],
    ['fields:\n  - {table: t, name: "x_a; drop", kind: text}', 'customFields.yaml.badName'],
    ['fields:\n  - {table: t, name: x_a, kind: script}', 'customFields.yaml.badKind'],
    ['fields: !include boese.yaml', 'customFields.yaml.tag'],
    ['a: &a [1,2]\nb: &b [*a,*a,*a,*a,*a,*a,*a,*a,*a,*a]\nc: [*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b,*b]\nfields: []', 'customFields.yaml.aliases']
  ])('lehnt ab: %s', (text, key) => {
    const result = parseYaml(text);
    expect(result.ok).toBe(false);
    if (!result.ok) expect(result.key).toBe(key);
  });

  it('zu groß', () => {
    const result = parseYaml(`fields: []\n# ${'x'.repeat(YAML_MAX_BYTES)}`);
    expect(!result.ok && result.key).toBe('customFields.yaml.tooLarge');
  });
});

describe('Namen aus Bezeichnungen', () => {
  it('Umlaute, Zeichen, Länge', () => {
    expect(fieldName('Kundennummer (alt)')).toBe('x_kundennummer_alt');
    expect(fieldName('Größe ÄÖÜ')).toBe('x_groesse_aeoeue');
    expect(fieldName('!!!')).toBe('');
    expect(slug('a'.repeat(50)).length).toBe(38);
  });
});

describe('Anpassungspaket mit Regeln, Prüfungen und Ansichten', () => {
  const DONE = { match: 'all' as const, items: [{ field: 'status', op: 'eq' as const, value: 'kunde' }] };
  const WITH_RULES: CustomField[] = [
    { ...FIELDS[0], rules: { visible_if: DONE, formula: 'concat(status)' } },
    { ...FIELDS[1], rules: {} }
  ];
  const CHECKS = [{ table: 'crm_organizations', condition: DONE, message_de: 'Nein', message_en: 'No' }];
  const VIEWS = [{ list: 'crm-organizations-list', name: 'Kunden', query: 'status=kunde', hidden: ['city'] }];

  it('Rundlauf', () => {
    const text = toYaml(WITH_RULES, CHECKS, VIEWS);
    const result = parseYaml(text);
    expect(result.ok).toBe(true);
    if (!result.ok) return;
    expect(result.fields[0].rules).toEqual({ visible_if: DONE, formula: 'concat(status)' });
    expect('rules' in result.fields[1]).toBe(false); // leere Regeln stehen nicht im Paket
    expect(result.checks).toEqual(CHECKS);
    expect(result.views).toEqual(VIEWS);
  });

  it('ohne checks und views wie bisher', () => {
    const result = parseYaml(toYaml(FIELDS));
    expect(result.ok && [result.checks, result.views]).toEqual([[], []]);
  });

  it.each([
    ['fields: []\nchecks: nein', 'customFields.yaml.badChecks'],
    ['fields: []\nchecks:\n  - {table: t}', 'customFields.yaml.badCheck'],
    ['fields: []\nviews:\n  - {name: x}', 'customFields.yaml.badView']
  ])('%s', (text, key) => {
    const result = parseYaml(text);
    expect(result.ok ? '' : result.key).toBe(key);
  });
});
