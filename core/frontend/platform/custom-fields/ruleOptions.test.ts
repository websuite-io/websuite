import { describe, expect, it } from 'vitest';
import type { CustomFieldTable } from '#core/api/customFields.ts';
import { conditionReady, describeCondition, packCondition, ruleFieldOptions } from './ruleOptions';

const t = (key: string) => ({ 'tickets.field.status': 'Status', 'tickets.status.done': 'Erledigt', 'customFields.rules.and': 'und', 'customFields.rules.op.empty': 'ist leer' })[key] ?? key;

const TABLE: CustomFieldTable = {
  name: 'tickets_tickets',
  module: 'tickets',
  label: 'tickets.title',
  label_columns: [],
  columns: [{ name: 'status', label: 'tickets.field.status', kind: 'choice', choices: [{ value: 'done', label: 'tickets.status.done' }] }],
  fields: [
    { id: '1', table: 'tickets_tickets', name: 'x_menge', label_de: 'Menge', label_en: '', kind: 'number', required: false, in_list: false, position: 0, options: {} },
    { id: '2', table: 'tickets_tickets', name: 'x_summe', label_de: 'Summe', label_en: '', kind: 'number', required: false, in_list: false, position: 1, options: {}, rules: { formula: 'x_menge * 2' } }
  ]
};

describe('Bedingungs-Editor', () => {
  it('bietet Spalten und Felder, ohne das Feld selbst', () => {
    const options = ruleFieldOptions(TABLE, t, 'de', 'x_menge');
    expect(options.map((o) => [o.name, o.type, o.computed ?? false])).toEqual([['status', 'text', false], ['x_summe', 'number', true]]);
    expect(options[0].choices).toEqual([{ value: 'done', label: 'Erledigt' }]);
  });

  it('beschreibt eine Bedingung für Menschen', () => {
    const options = ruleFieldOptions(TABLE, t, 'de');
    const text = describeCondition({ match: 'all', items: [{ field: 'status', op: 'eq', value: 'done' }, { field: 'x_menge', op: 'empty' }] }, options, t);
    expect(text).toBe('Status = Erledigt und Menge ist leer');
  });

  it('unvollständige Zeilen lassen sich nicht speichern; ohne Zeilen keine Bedingung', () => {
    expect(conditionReady({ match: 'all', items: [{ field: 'status', op: 'eq', value: '' }] })).toBe(false);
    expect(conditionReady({ match: 'all', items: [{ field: 'status', op: 'empty' }] })).toBe(true);
    expect(packCondition({ match: 'all', items: [] })).toBeUndefined();
  });
});
