import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';
import type { CustomCheck, CustomFieldDraft } from './customFields.ts';
import type { SavedViewSpec } from './savedViews.ts';

/**
 * Eigene Tabellen (Core 1.3.4, Stufe 4) - `/api/custom-tables` (`platform/custom_tables_api.py`).
 *
 * Eine eigene Tabelle ist wie eine kleine App ohne Code: ihre Felder sind Zusatzfelder
 * (`/api/custom-fields` mit `table = t_<slug>`), ihre Datensätze liegen unter `/api/db/t_<slug>`,
 * ihre Seiten unter `/daten/<slug>`. Rein, ohne Runes - damit es prüfbar bleibt.
 */

export interface CustomTableInfo {
  id: string;
  /** Technisch, fest: `t_fahrzeuge`. */
  name: string;
  /** Ohne `t_` - so steht sie in der Adresse (`/daten/fahrzeuge`). */
  slug: string;
  label_de: string;
  label_en: string;
  plural_de: string;
  plural_en: string;
  /** In der Sprache der Anfrage. */
  label: string;
  plural: string;
  icon: string;
  prefix: string;
  title_field: string;
  in_menu: boolean;
  /** Je Unternehmen (Core 1.3.5) - sonst gemeinsam für alle Unternehmen. */
  per_company?: boolean;
  position: number;
  can_write?: boolean;
  /** Nur für Administratoren. */
  read_groups?: string[];
  write_groups?: string[];
  records?: number;
}

export type CustomTableDraft = Pick<
  CustomTableInfo,
  'name' | 'label_de' | 'label_en' | 'plural_de' | 'plural_en' | 'icon' | 'prefix' | 'title_field' | 'in_menu' | 'per_company'
> & { read_groups: string[]; write_groups: string[] };

/** Wie am Server (`custom_tables.NAME`): `t_`, ein Buchstabe, dann `a-z`, `0-9` und einzelne `_`. */
export const TABLE_NAME_PATTERN = /^t_[a-z][a-z0-9]*(?:_[a-z0-9]+)*$/;
export const TABLE_NAME_MAX = 32;
/** Vorsilbe des Nummernkreises: Großbuchstaben und Ziffern, vorn ein Buchstabe. */
export const PREFIX_PATTERN = /^[A-Z][A-Z0-9]{0,7}$/;
export const EVERYONE = '*';
export const ADMINS = '@admin';

/** Die Felder, die ein Anpassungspaket und eine Sicherung für eine Tabelle tragen (`PACKAGE_KEYS`). */
export const PACKAGE_KEYS = [
  'name', 'label_de', 'label_en', 'plural_de', 'plural_en', 'icon', 'prefix', 'title_field', 'read_groups', 'write_groups', 'in_menu',
  'per_company'
] as const;

/** Der Name zu einer Bezeichnung: `Fahrzeuge (alt)` → `t_fahrzeuge_alt`. Leer, wenn nichts bleibt. */
export function tableName(label: string): string {
  const base = label
    .toLowerCase()
    .replace(/ä/g, 'ae')
    .replace(/ö/g, 'oe')
    .replace(/ü/g, 'ue')
    .replace(/ß/g, 'ss')
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^[^a-z]+/, '')
    .replace(/_+$/g, '')
    .slice(0, TABLE_NAME_MAX - 2)
    .replace(/_+$/g, '');
  return base ? `t_${base}` : '';
}

/** `t_fahrzeuge` → `/daten/fahrzeuge`, mit Kennung die Seite eines Datensatzes. */
export function tableHref(table: Pick<CustomTableInfo, 'slug'>, id?: string): string {
  const base = `/daten/${encodeURIComponent(table.slug)}`;
  return id ? `${base}/${encodeURIComponent(id)}` : base;
}

/** Der Schlüssel der Liste für Ansichten (`SavedView.list_key`) - der Name der Tabelle. */
export const listKey = (table: Pick<CustomTableInfo, 'name'>) => table.name;

/** Wie ein Datensatz heißt: sein Titel, sonst seine Nummer. */
export function recordTitle(row: { title?: unknown; display_id?: unknown }): string {
  const title = typeof row.title === 'string' ? row.title.trim() : '';
  return title || String(row.display_id ?? '');
}

/** Was „Wer darf“ zeigt: alle, nur Administratoren oder die Gruppen. */
export type AccessMode = 'all' | 'admin' | 'groups';

export function accessModeOf(groups: string[] | undefined): AccessMode {
  if (!groups?.length || groups.includes(ADMINS)) return 'admin';
  if (groups.includes(EVERYONE)) return 'all';
  return 'groups';
}

export function groupsFor(mode: AccessMode, chosen: string[]): string[] {
  if (mode === 'all') return [EVERYONE];
  if (mode === 'admin' || !chosen.length) return [ADMINS];
  return [...new Set(chosen)].sort((a, b) => a.localeCompare(b));
}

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

export async function loadCustomTables(): Promise<CustomTableInfo[]> {
  return (await parsed<{ tables: CustomTableInfo[] }>(await apiFetch('/api/custom-tables'))).tables;
}

export async function createCustomTable(draft: CustomTableDraft): Promise<CustomTableInfo> {
  return parsed<CustomTableInfo>(await apiFetch('/api/custom-tables', json('POST', draft)));
}

export async function updateCustomTable(id: string, patch: Partial<CustomTableDraft>): Promise<CustomTableInfo> {
  const { name: _n, ...rest } = patch;
  return parsed<CustomTableInfo>(await apiFetch(`/api/custom-tables/${encodeURIComponent(id)}`, json('PATCH', rest)));
}

export async function deleteCustomTable(id: string, confirm: string): Promise<{ records: number }> {
  return parsed<{ records: number }>(await apiFetch(`/api/custom-tables/${encodeURIComponent(id)}`, json('DELETE', { confirm })));
}

export interface TablesImportResult {
  tables_created: number;
  tables_updated: number;
  created: number;
  updated: number;
  checks: number;
  views: number;
}

export async function importCustomTables(
  tables: Partial<CustomTableDraft>[],
  fields: CustomFieldDraft[],
  checks: CustomCheck[],
  views: SavedViewSpec[]
): Promise<TablesImportResult> {
  return parsed<TablesImportResult>(await apiFetch('/api/custom-tables/import', json('POST', { tables, fields, checks, views })));
}
