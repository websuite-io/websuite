import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';
import type { FilterDef } from '#core/design/data-table/dataTable.ts';
import { appPath } from '#core/design/safeHref.ts';
import { TYPE_OF_KIND, formulaValue, matches, type Condition, type RuleType } from './customRules.ts';

/**
 * Zusatzfelder (Core 1.3.4) - `/api/custom-fields` (`platform/custom_fields_api.py`).
 *
 * Ein Admin legt an Tabellen, die ein Modul freigibt (`Table.customizable`), eigene Felder an.
 * Die Werte kommen in `/api/db` als Spalten `x_…` mit; hier stehen die Definitionen und was die
 * Datentabelle und die Formulare daraus machen. Rein, ohne Runes - damit es prüfbar bleibt.
 */

export type CustomFieldKind = 'text' | 'longtext' | 'number' | 'date' | 'choice' | 'boolean' | 'reference';

export const CUSTOM_FIELD_KINDS: CustomFieldKind[] = ['text', 'longtext', 'number', 'date', 'choice', 'boolean', 'reference'];

export interface CustomFieldChoice {
  value: string;
  label_de: string;
  label_en: string;
}

export interface CustomFieldOptions {
  max_length?: number;
  min?: number;
  max?: number;
  choices?: CustomFieldChoice[];
  target?: string;
}

/** Regeln ohne Code (Stufe 3) - Daten, kein Code; geprüft am Server (`custom_rules.py`). */
export interface CustomFieldRules {
  required_if?: Condition;
  visible_if?: Condition;
  /** Berechneter Wert - der Server rechnet bei jedem Speichern, das Feld ist nur zu lesen. */
  formula?: string;
}

export interface CustomField {
  id: string;
  table: string;
  name: string;
  label_de: string;
  label_en: string;
  kind: CustomFieldKind;
  required: boolean;
  in_list: boolean;
  position: number;
  options: CustomFieldOptions;
  rules?: CustomFieldRules;
}

/** Eine eingebaute Spalte, die das Modul für Regeln freigibt (`Table.rule_columns`) - Bezeichnungen als Schlüssel für `t()`. */
export interface RuleColumn {
  name: string;
  label: string;
  kind: CustomFieldKind;
  choices?: { value: string; label: string }[];
}

/** Eine Prüfung beim Speichern: trifft die Bedingung zu, scheitert das Speichern mit der Meldung. */
export interface CustomCheck {
  id?: string;
  table?: string;
  condition: Condition;
  message_de: string;
  message_en: string;
}

export interface CustomFieldTable {
  name: string;
  module: string;
  /** Schlüssel für `t()`. */
  label: string;
  /** Spalten, die einen Datensatz benennen - für Verweise. */
  label_columns: string[];
  /** Die Seite einer Zeile (`/crm/organisation/{id}`), vom Modul gemeldet - leer: kein Link. */
  row_href?: string;
  /** Eine eigene Tabelle (Stufe 4) - ihre Felder verwaltet Einstellungen → Eigene Tabellen. */
  custom?: boolean;
  /** Eingebaute Spalten für Regeln. */
  columns?: RuleColumn[];
  checks?: CustomCheck[];
  fields: CustomField[];
}

/**
 * Felder an einer Tabelle, die gerade kein Modul als anpassbar meldet - sie ruhen (nur für Admins).
 * `removed`: Modul entfernt oder Tabelle nicht mehr anpassbar; `disabled`: Modul aus.
 */
export interface RestingCustomFields {
  table: string;
  module: string;
  reason: 'removed' | 'disabled';
  /** Je Feld dazu, wie viele Werte daran hängen. */
  fields: (CustomField & { values: number })[];
  /** Wie viele Werte daran hängen. */
  values: number;
}

/** Dieselben Grenzen wie am Server (`database/custom_fields.py`). */
export const CUSTOM_FIELD_LIMITS = {
  label: 80,
  choices: 100,
  text: 1000,
  longtext: 10000,
  defaultText: 255
} as const;

/** `x_` und danach `a-z`, `0-9`, `_` (kein `__`) - wie `NAME` am Server. */
export const NAME_PATTERN = /^x_[a-z0-9](?:[a-z0-9]|_(?!_)){0,37}$/;

// --- Server ------------------------------------------------------------------------------------

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || body === null) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

interface Overview {
  tables: CustomFieldTable[];
  /** Nur für Admins. */
  resting?: RestingCustomFields[];
}

let cache: Promise<Overview> | null = null;

function overview(fresh: boolean): Promise<Overview> {
  if (!cache || fresh) {
    cache = apiFetch('/api/custom-fields')
      .then((r) => parsed<Overview>(r))
      .catch((e) => {
        cache = null;
        throw e;
      });
  }
  return cache;
}

/** Alle anpassbaren Tabellen, die dieses Konto lesen darf, mit ihren Feldern - einmal je Sitzung. */
export async function loadCustomFieldTables(fresh = false): Promise<CustomFieldTable[]> {
  return (await overview(fresh)).tables;
}

/** Ruhende Felder (Modul aus oder entfernt) - nur Admins bekommen welche. */
export async function loadRestingCustomFields(fresh = false): Promise<RestingCustomFields[]> {
  return (await overview(fresh)).resting ?? [];
}

/** Die Felder einer Tabelle - leer, wenn sie keine hat oder das Konto sie nicht lesen darf. */
export async function loadCustomFields(table: string): Promise<CustomField[]> {
  const tables = await loadCustomFieldTables().catch(() => []);
  return tables.find((entry) => entry.name === table)?.fields ?? [];
}

export function forgetCustomFields(): void {
  cache = null;
}

// --- Rückverweise ------------------------------------------------------------------------------

/** Eine Zeile, die über ein Verweis-Feld hierher zeigt. */
export interface BacklinkRow {
  id: string;
  label: string;
  display_id: string;
}

/** Ein Verweis-Feld einer Tabelle und die Zeilen, die damit hierher zeigen (`custom_fields.backlinks`). */
export interface BacklinkGroup {
  table: string;
  /** Schlüssel für `t()` - bei einer eigenen Tabelle (`custom`) schon der Name. */
  label: string;
  custom: boolean;
  row_href: string;
  field: Pick<CustomField, 'name' | 'label_de' | 'label_en'>;
  /** Alle, die das Konto sieht - `rows` hat höchstens `limit` davon. */
  total: number;
  rows: BacklinkRow[];
}

/** Wer zeigt auf diese Zeile? Leer, wenn die Tabelle keine Zusatzfelder hat oder das Konto sie nicht sieht. */
export async function loadBacklinks(table: string, id: string): Promise<BacklinkGroup[]> {
  const query = new URLSearchParams({ table, id });
  const response = await apiFetch(`/api/custom-fields/backlinks?${query}`);
  if (response.status === 404) return [];
  return (await parsed<{ groups: BacklinkGroup[] }>(response)).groups;
}

/** Die Überschrift einer Gruppe: Tabelle · Feld. */
export function backlinkTitle(group: BacklinkGroup, locale: string, translate: (key: string) => string): string {
  const table = group.custom ? group.label : translate(group.label);
  return `${table} · ${fieldLabel(group.field, locale)}`;
}

/** Wie viele Zeilen nicht in der Liste stehen (über der Grenze). */
export function backlinksHidden(group: Pick<BacklinkGroup, 'total' | 'rows'>): number {
  return Math.max(0, group.total - group.rows.length);
}

export type CustomFieldDraft = Omit<CustomField, 'id' | 'position'>;

export async function createCustomField(draft: CustomFieldDraft): Promise<CustomField> {
  const field = await parsed<CustomField>(await apiFetch('/api/custom-fields', json('POST', draft)));
  forgetCustomFields();
  return field;
}

export async function updateCustomField(id: string, patch: Partial<CustomFieldDraft>): Promise<CustomField> {
  const { table: _t, name: _n, kind: _k, ...rest } = patch;
  const field = await parsed<CustomField>(await apiFetch(`/api/custom-fields/${encodeURIComponent(id)}`, json('PATCH', rest)));
  forgetCustomFields();
  return field;
}

export async function deleteCustomField(id: string): Promise<{ values: number }> {
  const result = await parsed<{ values: number }>(await apiFetch(`/api/custom-fields/${encodeURIComponent(id)}`, json('DELETE')));
  forgetCustomFields();
  return result;
}

export async function reorderCustomFields(table: string, ids: string[]): Promise<void> {
  await parsed(await apiFetch('/api/custom-fields/order', json('POST', { table, ids })));
  forgetCustomFields();
}

export interface ImportResult {
  created: number;
  updated: number;
  checks: number;
  views: number;
}

export async function importCustomFields(
  fields: CustomFieldDraft[],
  checks: CustomCheck[] = [],
  views: unknown[] = []
): Promise<ImportResult> {
  const result = await parsed<ImportResult>(await apiFetch('/api/custom-fields/import', json('POST', { fields, checks, views })));
  forgetCustomFields();
  return result;
}

/** Die Prüfungen einer Tabelle ersetzen (nur Admins). */
export async function saveCustomChecks(table: string, checks: CustomCheck[]): Promise<CustomCheck[]> {
  const body = checks.map(({ condition, message_de, message_en }) => ({ condition, message_de, message_en }));
  const result = await parsed<{ checks: CustomCheck[] }>(
    await apiFetch(`/api/custom-fields/checks/${encodeURIComponent(table)}`, json('PUT', { checks: body }))
  );
  forgetCustomFields();
  return result.checks;
}

// --- Anzeige -----------------------------------------------------------------------------------

/** Die Bezeichnung in der Sprache der Seite - Englisch fällt auf Deutsch zurück. */
export function fieldLabel(field: Pick<CustomField, 'label_de' | 'label_en'>, locale: string): string {
  return locale.startsWith('en') && field.label_en ? field.label_en : field.label_de;
}

export function choiceLabel(field: CustomField, value: unknown, locale: string): string {
  const choice = field.options.choices?.find((c) => c.value === value);
  return choice ? fieldLabel(choice, locale) : String(value ?? '');
}

/** Leer im Sinne eines Formulars: nichts, leerer Text. `false` ist ein Wert. */
export function isEmpty(value: unknown): boolean {
  return value === undefined || value === null || (typeof value === 'string' && !value.trim());
}

/**
 * Was ein Formular an den Server schickt: Zahlen als Zahl, leer als `null` - so leert ein
 * geleertes Feld den Wert, statt einen leeren Text zu speichern.
 */
export function toPayload(fields: CustomField[], values: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const field of fields) {
    if (!(field.name in values)) continue;
    const value = values[field.name];
    if (field.kind === 'boolean') out[field.name] = value === true;
    else if (isEmpty(value)) out[field.name] = null;
    else if (field.kind === 'number') out[field.name] = Number(String(value).replace(',', '.'));
    else out[field.name] = typeof value === 'string' ? value.trim() : value;
  }
  return out;
}

/**
 * Die Zusatzfelder aus dem Entwurf eines Formulars, die sich gegenüber der Zeile geändert haben -
 * leer wird `null` (der Wert wird geleert). Unverändertes bleibt weg: ein Wert, den es so nicht
 * mehr gibt (eine entfernte Auswahl), soll das Speichern der anderen Felder nicht aufhalten.
 * Geprüft wird am Server.
 */
export function customPayload(draft: Record<string, unknown>, original: Record<string, unknown> = {}): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const [key, raw] of Object.entries(draft)) {
    if (!key.startsWith('x_')) continue;
    const value = typeof raw === 'string' ? raw.trim() || null : raw === undefined || raw === '' ? null : raw;
    if (value === (original[key] ?? null)) continue;
    out[key] = value;
  }
  return out;
}

/** Die `x_…`-Werte einer Zeile - als Anfang eines Entwurfs. */
export function customValues(row: object | null | undefined): Record<string, unknown> {
  return Object.fromEntries(Object.entries(row ?? {}).filter(([key]) => key.startsWith('x_')));
}

/**
 * Die Adresse einer Zeile aus der Vorlage, die das Modul meldet (`/crm/organisation/{id}`) - nur
 * ein Pfad dieser App (`appPath`), sonst `undefined`.
 */
export function rowHref(template: string | undefined, id: unknown): string | undefined {
  if (!template || typeof id !== 'string' || !id) return undefined;
  return appPath(template.replaceAll('{id}', encodeURIComponent(id)));
}

/** Pflichtfelder ohne Wert - bevor der Server es sagt (ohne Bedingungen; mit: `fieldStates`). */
export function missingRequired(fields: CustomField[], values: Record<string, unknown>): CustomField[] {
  return fields.filter((f) => f.required && f.kind !== 'boolean' && isEmpty(values[f.name]));
}

// --- Regeln im Formular ------------------------------------------------------------------------

/** Feld -> Typ in Regeln: die freigegebenen Spalten und die Zusatzfelder der Tabelle. */
export function ruleTypes(table: Pick<CustomFieldTable, 'fields' | 'columns'>): Record<string, RuleType> {
  const out: Record<string, RuleType> = {};
  for (const column of table.columns ?? []) out[column.name] = TYPE_OF_KIND[column.kind] ?? 'text';
  for (const field of table.fields) out[field.name] = TYPE_OF_KIND[field.kind] ?? 'text';
  return out;
}

export interface FieldState {
  visible: boolean;
  /** Pflicht - fest oder weil „Pflicht wenn“ zutrifft (dann `conditional`). */
  required: boolean;
  conditional: boolean;
  /** Berechnet: nur zu lesen, `value` ist der Wert, den der Server speichern wird. */
  computed: boolean;
  value?: unknown;
}

/**
 * Was ein Formular aus den Regeln macht - dieselbe Logik wie am Server (`custom_fields.enforce`,
 * `compute`). `record`: die Zeile mit allen Spalten und dem Entwurf darüber.
 */
export function fieldStates(table: Pick<CustomFieldTable, 'fields' | 'columns'>, record: Record<string, unknown>): Record<string, FieldState> {
  const types = ruleTypes(table);
  const computed = new Set(table.fields.filter((f) => f.rules?.formula).map((f) => f.name));
  const formulaTypes = Object.fromEntries(Object.entries(types).filter(([name]) => !computed.has(name)));
  const values: Record<string, unknown> = { ...record };
  const out: Record<string, FieldState> = {};
  for (const field of table.fields) {
    if (field.rules?.formula) values[field.name] = formulaValue(field.rules.formula, formulaTypes, record);
  }
  for (const field of table.fields) {
    const rules = field.rules ?? {};
    const visible = rules.visible_if ? matches(rules.visible_if, values, types) : true;
    const conditional = !rules.formula && Boolean(rules.required_if) && matches(rules.required_if, values, types);
    out[field.name] = {
      visible,
      required: visible && !rules.formula && (field.required || conditional),
      conditional,
      computed: Boolean(rules.formula),
      value: rules.formula ? values[field.name] : undefined
    };
  }
  return out;
}

// --- Datentabelle ------------------------------------------------------------------------------

/** Die Spalte einer Liste zu einem Feld - `id` ist der Name (`x_…`), sortiert wird danach. */
export function customFieldColumns(fields: CustomField[], locale: string) {
  return fields.map((field) => ({
    id: field.name,
    label: fieldLabel(field, locale),
    sort: field.kind === 'longtext' ? undefined : field.name
  }));
}

/** Ausgeblendet, solange das Feld nicht „in Liste zeigen“ hat. */
export function hiddenCustomColumns(fields: CustomField[]): string[] {
  return fields.filter((f) => !f.in_list).map((f) => f.name);
}

/** Sortierbare Spalten für `TableConfig.sortable`. */
export function sortableCustomColumns(fields: CustomField[]): string[] {
  return fields.filter((f) => f.kind !== 'longtext').map((f) => f.name);
}

/**
 * Filter der Datentabelle zu den Feldern. Der Schlüssel in der Adresse ist der Name (`x_…`) -
 * er kann mit keinem Filter eines Moduls zusammenstoßen, die beginnen nie mit `x_`.
 */
export function customFieldFilters(fields: CustomField[], locale: string, yesNo: { yes: string; no: string }): FilterDef[] {
  const out: FilterDef[] = [];
  for (const field of fields) {
    const base = { key: field.name, label: fieldLabel(field, locale), column: field.name };
    switch (field.kind) {
      case 'text':
      case 'longtext':
        out.push({ ...base, kind: 'text' });
        break;
      case 'number':
        out.push({ ...base, kind: 'number' });
        break;
      case 'date':
        out.push({ ...base, kind: 'date' });
        break;
      case 'boolean':
        out.push({ ...base, kind: 'select', options: [{ value: 'true', label: yesNo.yes }, { value: 'false', label: yesNo.no }] });
        break;
      case 'choice':
        out.push({
          ...base,
          kind: 'choice',
          options: (field.options.choices ?? []).map((c) => ({ value: c.value, label: fieldLabel(c, locale) }))
        });
        break;
      case 'reference':
        out.push({ ...base, kind: 'empty' });
        break;
    }
  }
  return out;
}

/** Der Name eines Datensatzes aus seinen benennenden Spalten (`label_columns`). */
export function recordLabel(row: Record<string, unknown>, columns: string[]): string {
  const parts = columns.map((c) => String(row[c] ?? '').trim()).filter(Boolean);
  return parts.join(' ') || String(row.display_id ?? row.id ?? '');
}

/**
 * Eine Liste um die Zusatzfelder erweitern: ihre Filter dazu, nach ihnen sortieren. Jede Stelle,
 * die dieselbe Liste liest (etwa die Anrufrunde), nimmt dieselbe Beschreibung - sonst gälte ein
 * Filter aus der Adresse dort nicht.
 */
export function withCustomFields<C extends { filters: FilterDef[]; sortable: string[] }>(
  config: C,
  fields: CustomField[],
  locale: string,
  yesNo: { yes: string; no: string }
): C {
  if (!fields.length) return config;
  return {
    ...config,
    filters: [...config.filters, ...customFieldFilters(fields, locale, yesNo)],
    sortable: [...config.sortable, ...sortableCustomColumns(fields)]
  };
}
