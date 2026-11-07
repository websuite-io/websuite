import { fieldLabel, type CustomFieldTable } from '#core/api/customFields.ts';
import { TYPE_OF_KIND, needsValue, type Condition, type ConditionItem, type RuleType } from '#core/api/customRules.ts';

/**
 * Was der Bedingungs-Editor zur Wahl stellt: die eingebauten Spalten, die das Modul freigibt
 * (`columns`), und die Zusatzfelder der Tabelle - mit Typ und, bei Auswahlen, den Möglichkeiten.
 * Rein, ohne Runes - damit es prüfbar bleibt.
 */

export interface RuleFieldOption {
  name: string;
  label: string;
  type: RuleType;
  choices?: { value: string; label: string }[];
  /** Berechnet - darf in keinem Ausdruck stehen. */
  computed?: boolean;
}

type Translate = (key: string, params?: Record<string, string | number>) => string;

export function ruleFieldOptions(table: CustomFieldTable, t: Translate, locale: string, exclude = ''): RuleFieldOption[] {
  const out: RuleFieldOption[] = [];
  for (const column of table.columns ?? []) {
    out.push({
      name: column.name,
      label: t(column.label),
      type: TYPE_OF_KIND[column.kind] ?? 'text',
      choices: column.choices?.map((c) => ({ value: c.value, label: c.label ? t(c.label) : c.value }))
    });
  }
  for (const field of table.fields) {
    if (field.name === exclude) continue;
    out.push({
      name: field.name,
      label: fieldLabel(field, locale),
      type: TYPE_OF_KIND[field.kind] ?? 'text',
      choices: field.kind === 'choice' ? (field.options.choices ?? []).map((c) => ({ value: c.value, label: fieldLabel(c, locale) })) : undefined,
      computed: Boolean(field.rules?.formula)
    });
  }
  return out;
}

const OP_SIGNS: Record<string, string> = { eq: '=', neq: '≠', gt: '>', lt: '<' };

/** Eine Bedingung in einer Zeile für Menschen: „Status = Erledigt und Menge > 10“. */
export function describeCondition(condition: Condition | null | undefined, options: RuleFieldOption[], t: Translate): string {
  if (!condition?.items?.length) return '';
  const parts = condition.items.map((item) => describeItem(item, options, t));
  return parts.join(condition.match === 'any' ? ` ${t('customFields.rules.or')} ` : ` ${t('customFields.rules.and')} `);
}

function describeItem(item: ConditionItem, options: RuleFieldOption[], t: Translate): string {
  const option = options.find((o) => o.name === item.field);
  const label = option?.label ?? item.field;
  const op = OP_SIGNS[item.op] ?? t(`customFields.rules.op.${item.op}`);
  if (!needsValue(item.op)) return `${label} ${op}`;
  let value = String(item.value ?? '');
  if (option?.choices) value = option.choices.find((c) => c.value === item.value)?.label ?? value;
  if (option?.type === 'boolean') value = item.value ? t('customFields.yes') : t('customFields.no');
  return `${label} ${op} ${value}`;
}

/** Eine neue, leere Zeile - das erste Feld, „=“. */
export function newItem(options: RuleFieldOption[]): ConditionItem {
  const first = options[0];
  return { field: first?.name ?? '', op: 'eq', value: first?.type === 'boolean' ? true : '' };
}

/** Ist jede Zeile vollständig? Sonst lässt sich nicht speichern. */
export function conditionReady(condition: Condition | null | undefined): boolean {
  return (condition?.items ?? []).every(
    (item) => item.field && (!needsValue(item.op) || (item.value !== '' && item.value !== null && item.value !== undefined))
  );
}

/** Für den Server: ohne Zeilen keine Bedingung. */
export function packCondition(condition: Condition | null | undefined): Condition | undefined {
  return condition?.items?.length ? { match: condition.match, items: condition.items } : undefined;
}
