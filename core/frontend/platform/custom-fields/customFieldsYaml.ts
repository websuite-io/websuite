import { Document, parseDocument } from 'yaml';
import { NAME_PATTERN, CUSTOM_FIELD_KINDS, type CustomCheck, type CustomField, type CustomFieldDraft } from '#core/api/customFields.ts';
import type { SavedViewSpec } from '#core/api/savedViews.ts';

/**
 * Das Anpassungspaket der Zusatzfelder (Stufe 1, Core 1.3.4) - die Definitionen als YAML, ohne
 * Werte. Dieselbe Bibliothek und dieselben Grenzen wie das Dashboard (`yaml`, 256 KB, keine
 * Tags, wenige Aliase):
 *
 *     version: 1
 *     fields:
 *       - table: crm_organizations
 *         name: x_kundennummer
 *         kind: text                 # text · longtext · number · date · choice · boolean · reference
 *         label_de: Kundennummer
 *         label_en: Customer number
 *         required: false
 *         in_list: true
 *         options: { max_length: 20 }
 *         rules:                     # Regeln ohne Code (Stufe 3), alle wahlweise
 *           visible_if: { match: all, items: [{ field: status, op: eq, value: kunde }] }
 *           required_if: { match: any, items: [{ field: x_umsatz, op: gt, value: 10000 }] }
 *           formula: round(x_umsatz * 0.19, 2)
 *     checks:                        # Prüfungen beim Speichern - ersetzen die der genannten Tabellen
 *       - table: crm_organizations
 *         condition: { match: all, items: [{ field: x_umsatz, op: lt, value: 0 }] }
 *         message_de: Umsatz darf nicht negativ sein.
 *         message_en: Revenue must not be negative.
 *     views:                         # Ansichten für alle (gleiche Liste und Name: geändert)
 *       - { list: crm-organizations-list, name: Kunden, query: status=kunde, hidden: [city] }
 *
 * Hier wird nur gelesen und grob vorsortiert; geprüft wird am Server, mit denselben Regeln wie
 * beim Anlegen in der Oberfläche (`custom_fields.clean_definition`) - jeder Weg gleich.
 */

export const YAML_MAX_BYTES = 256 * 1024;
const MAX_ALIASES = 20;
const MAX_FIELDS = 1000;
const MAX_CHECKS = 1000;
const MAX_VIEWS = 1000;

/** Was eine Definition tragen darf - alles andere fällt weg. */
const KEYS = ['table', 'name', 'kind', 'label_de', 'label_en', 'required', 'in_list', 'options', 'rules'] as const;

export type YamlResult =
  | { ok: true; fields: CustomFieldDraft[]; checks: CustomCheck[]; views: SavedViewSpec[] }
  | { ok: false; key: string; params?: Record<string, string | number> };

export function toYaml(fields: CustomField[], checks: CustomCheck[] = [], views: SavedViewSpec[] = []): string {
  const rows = fields.map((f) => {
    const row: Record<string, unknown> = {};
    for (const key of KEYS) {
      const value = f[key];
      if ((key === 'options' || key === 'rules') && (!value || !Object.keys(value as object).length)) continue;
      if (key === 'label_en' && !value) continue;
      row[key] = value;
    }
    return row;
  });
  const doc: Record<string, unknown> = { version: 1, fields: rows };
  if (checks.length) {
    doc.checks = checks.map(({ table, condition, message_de, message_en }) =>
      message_en ? { table, condition, message_de, message_en } : { table, condition, message_de }
    );
  }
  if (views.length) doc.views = views.map(({ list, name, query, hidden }) => ({ list, name, query, hidden }));
  return new Document(doc).toString({ lineWidth: 0 });
}

const isPlain = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === 'object' && !Array.isArray(v) && Object.getPrototypeOf(v) === Object.prototype;

export function parseYaml(text: string): YamlResult {
  if (new TextEncoder().encode(text).length > YAML_MAX_BYTES) {
    return { ok: false, key: 'customFields.yaml.tooLarge', params: { max: YAML_MAX_BYTES / 1024 } };
  }
  const doc = parseDocument(text, { prettyErrors: true, uniqueKeys: true, schema: 'core', merge: false });
  const error = doc.errors[0];
  if (error) return { ok: false, key: 'customFields.yaml.syntax', params: { line: error.linePos?.[0]?.line ?? 1 } };
  if (doc.warnings.length) return { ok: false, key: 'customFields.yaml.tag' };
  let data: unknown;
  try {
    data = doc.toJS({ maxAliasCount: MAX_ALIASES });
  } catch {
    return { ok: false, key: 'customFields.yaml.aliases' };
  }
  if (!isPlain(data) || !Array.isArray(data.fields)) return { ok: false, key: 'customFields.yaml.noFields' };
  if (data.version !== undefined && data.version !== 1) {
    return { ok: false, key: 'customFields.yaml.version', params: { version: String(data.version) } };
  }
  if (data.fields.length > MAX_FIELDS) return { ok: false, key: 'customFields.yaml.tooMany', params: { max: MAX_FIELDS } };
  const fields: CustomFieldDraft[] = [];
  for (const [index, raw] of data.fields.entries()) {
    const position = index + 1;
    if (!isPlain(raw)) return { ok: false, key: 'customFields.yaml.notObject', params: { position } };
    if (typeof raw.table !== 'string' || typeof raw.name !== 'string' || !NAME_PATTERN.test(raw.name)) {
      return { ok: false, key: 'customFields.yaml.badName', params: { position } };
    }
    if (!CUSTOM_FIELD_KINDS.includes(raw.kind as never)) {
      return { ok: false, key: 'customFields.yaml.badKind', params: { position, kind: String(raw.kind) } };
    }
    const clean: Record<string, unknown> = {};
    for (const key of KEYS) if (raw[key] !== undefined) clean[key] = raw[key];
    fields.push({
      label_de: '',
      label_en: '',
      required: false,
      in_list: false,
      options: {},
      ...(clean as Partial<CustomFieldDraft>)
    } as CustomFieldDraft);
  }
  const checks: CustomCheck[] = [];
  if (data.checks !== undefined) {
    if (!Array.isArray(data.checks) || data.checks.length > MAX_CHECKS) return { ok: false, key: 'customFields.yaml.badChecks' };
    for (const [index, raw] of data.checks.entries()) {
      if (!isPlain(raw) || typeof raw.table !== 'string' || !isPlain(raw.condition) || typeof raw.message_de !== 'string') {
        return { ok: false, key: 'customFields.yaml.badCheck', params: { position: index + 1 } };
      }
      checks.push({
        table: raw.table,
        condition: raw.condition as unknown as CustomCheck['condition'],
        message_de: raw.message_de,
        message_en: typeof raw.message_en === 'string' ? raw.message_en : ''
      });
    }
  }
  const views: SavedViewSpec[] = [];
  if (data.views !== undefined) {
    if (!Array.isArray(data.views) || data.views.length > MAX_VIEWS) return { ok: false, key: 'customFields.yaml.badViews' };
    for (const [index, raw] of data.views.entries()) {
      if (!isPlain(raw) || typeof raw.list !== 'string' || typeof raw.name !== 'string') {
        return { ok: false, key: 'customFields.yaml.badView', params: { position: index + 1 } };
      }
      views.push({
        list: raw.list,
        name: raw.name,
        query: typeof raw.query === 'string' ? raw.query : '',
        hidden: Array.isArray(raw.hidden) ? raw.hidden.filter((c): c is string => typeof c === 'string') : []
      });
    }
  }
  return { ok: true, fields, checks, views };
}
