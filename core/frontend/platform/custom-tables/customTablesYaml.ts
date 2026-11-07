import { Document, parseDocument } from 'yaml';
import type { CustomCheck, CustomField, CustomFieldDraft } from '#core/api/customFields.ts';
import type { SavedViewSpec } from '#core/api/savedViews.ts';
import { PACKAGE_KEYS, TABLE_NAME_PATTERN, type CustomTableDraft, type CustomTableInfo } from '#core/api/customTables.ts';
import { parseYaml, toYaml } from '../custom-fields/customFieldsYaml';

/**
 * Das Anpassungspaket der eigenen Tabellen (Core 1.3.4, Stufe 4) - dasselbe Format wie das der
 * Zusatzfelder, oben dazu die Tabellen. Ohne Datensätze.
 *
 *     version: 1
 *     tables:
 *       - name: t_fahrzeuge
 *         label_de: Fahrzeug
 *         plural_de: Fahrzeuge
 *         icon: Wrench
 *         prefix: FZ
 *         title_field: x_kennzeichen
 *         read_groups: ['*']
 *         write_groups: [Werkstatt]
 *         in_menu: true
 *     fields: [...]     # wie im Paket der Zusatzfelder, mit table: t_fahrzeuge
 *     checks: [...]
 *     views: [...]      # list: t_fahrzeuge
 *
 * Gelesen und grob vorsortiert wird hier; geprüft am Server (`custom_tables.import_package`) - mit
 * denselben Regeln wie beim Anlegen in der Oberfläche.
 */

const MAX_TABLES = 100;

export type TablesYamlResult =
  | { ok: true; tables: Partial<CustomTableDraft>[]; fields: CustomFieldDraft[]; checks: CustomCheck[]; views: SavedViewSpec[] }
  | { ok: false; key: string; params?: Record<string, string | number> };

export function toTablesYaml(
  tables: CustomTableInfo[],
  fields: CustomField[],
  checks: CustomCheck[] = [],
  views: SavedViewSpec[] = []
): string {
  const rest = parseDocument(toYaml(fields, checks, views)).toJS() as Record<string, unknown>;
  const rows = tables.map((table) => {
    const row: Record<string, unknown> = {};
    for (const key of PACKAGE_KEYS) {
      const value = table[key as keyof CustomTableInfo];
      if (value === undefined || ((key === 'label_en' || key === 'plural_en' || key === 'prefix' || key === 'title_field') && !value)) continue;
      row[key] = value;
    }
    return row;
  });
  return new Document({ version: 1, tables: rows, ...Object.fromEntries(Object.entries(rest).filter(([k]) => k !== 'version')) }).toString({
    lineWidth: 0
  });
}

const isPlain = (v: unknown): v is Record<string, unknown> =>
  !!v && typeof v === 'object' && !Array.isArray(v) && Object.getPrototypeOf(v) === Object.prototype;

export function parseTablesYaml(text: string): TablesYamlResult {
  // Größe, Syntax, Tags, Aliase und die Felder prüft das Paket der Zusatzfelder.
  const base = parseYaml(text);
  if (!base.ok) return base;
  const data = parseDocument(text, { uniqueKeys: true, schema: 'core', merge: false }).toJS({ maxAliasCount: 20 }) as Record<string, unknown>;
  if (!Array.isArray(data.tables)) return { ok: false, key: 'customTables.yaml.noTables' };
  if (data.tables.length > MAX_TABLES) return { ok: false, key: 'customFields.yaml.tooMany', params: { max: MAX_TABLES } };
  const tables: Partial<CustomTableDraft>[] = [];
  for (const [index, raw] of data.tables.entries()) {
    if (!isPlain(raw) || typeof raw.name !== 'string' || !TABLE_NAME_PATTERN.test(raw.name)) {
      return { ok: false, key: 'customTables.yaml.badTable', params: { position: index + 1 } };
    }
    const clean: Record<string, unknown> = {};
    for (const key of PACKAGE_KEYS) if (raw[key] !== undefined) clean[key] = raw[key];
    tables.push(clean as Partial<CustomTableDraft>);
  }
  return { ok: true, tables, fields: base.fields, checks: base.checks, views: base.views };
}
