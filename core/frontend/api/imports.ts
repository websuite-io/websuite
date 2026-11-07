import { csrfToken } from './csrf';
import { db } from './db';
import { apiFetch, failureMessage, readJson } from './http';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';

/**
 * Import aus CSV, Excel und vCard und Export einer Liste (Core 1.3.8) - `/api/imports`,
 * `/api/export` (`platform/imports.py`, `platform/list_export.py`).
 */

export interface ImportField {
  key: string;
  /** Bei Feldern des Moduls ein Schlüssel für `t()`, bei Zusatzfeldern (`custom`) schon der Name. */
  label: string;
  required: boolean;
  custom?: boolean;
}

export interface ImportAnalysis {
  kind: 'csv' | 'xlsx' | 'vcard';
  headers: string[];
  sample: string[][];
  total: number;
  fields: ImportField[];
  /** Spalte (Index als Text) -> Feld. */
  mapping: Record<string, string>;
  duplicate_key: string;
}

export type DuplicateMode = 'skip' | 'update' | 'create';

export interface ImportRow {
  row: number;
  status: 'created' | 'updated' | 'skipped' | 'failed';
  message?: string;
  field?: string;
  id?: string;
  label?: string;
  duplicate?: { id: string; label: string };
}

export interface ImportReport {
  counts: { created: number; updated: number; skipped: number; failed: number };
  rows: ImportRow[];
  total: number;
  truncated: boolean;
  dry_run: boolean;
  /** Probe-Lauf einer grossen Datei: nur die ersten `checked` Zeilen geprueft. */
  limited?: boolean;
  checked?: number;
}

async function post<T>(path: string, form: FormData): Promise<T> {
  const response = await apiFetch(path, { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export function analyzeImport(name: string, file: File): Promise<ImportAnalysis> {
  const form = new FormData();
  form.append('file', file);
  return post(`/api/imports/${encodeURIComponent(name)}/analyze`, form);
}

export function runImport(
  name: string,
  file: File,
  mapping: Record<string, string>,
  options: { duplicates: DuplicateMode; dryRun: boolean }
): Promise<ImportReport> {
  const form = new FormData();
  form.append('file', file);
  form.append('mapping', JSON.stringify(Object.fromEntries(Object.entries(mapping).filter(([, field]) => field))));
  form.append('duplicates', options.duplicates);
  if (options.dryRun) form.append('dry_run', '1');
  return post(`/api/imports/${encodeURIComponent(name)}/run`, form);
}

/** Welche Felder noch fehlen, die Pflicht sind - bevor ein Lauf startet. */
export function missingRequired(fields: ImportField[], mapping: Record<string, string>): ImportField[] {
  const used = new Set(Object.values(mapping));
  return fields.filter((field) => field.required && !used.has(field.key));
}

// --- Export ---------------------------------------------------------------------------------------

export interface ExportColumn {
  column: string;
  label: string;
}

/** Die Abfrage der Liste ohne Blättern - genau die Zeilen, die Filter und Suche treffen. */
export function exportQuery(table: string, state: TableState, config: TableConfig): string {
  const steps = toSteps(state, config).filter((step) => step.op !== 'range');
  const builder = applySteps(db.from(table).select('*'), steps) as { queryString(shaping: boolean): string };
  return builder.queryString(true).replace(/^\?/, '');
}

export async function downloadList(
  table: string,
  state: TableState,
  config: TableConfig,
  options: { format: 'csv' | 'xlsx'; columns?: ExportColumn[]; filename?: string }
): Promise<void> {
  const params = new URLSearchParams(exportQuery(table, state, config));
  params.set('format', options.format);
  if (options.columns?.length) {
    params.set('columns', options.columns.map((c) => c.column).join(','));
    params.set('labels', JSON.stringify(options.columns.map((c) => c.label)));
  }
  if (options.filename) params.set('filename', options.filename);
  const response = await apiFetch(`/api/export/${encodeURIComponent(table)}?${params}`);
  if (!response.ok) throw new Error(failureMessage(response, await readJson(response)));
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${options.filename || table}.${options.format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
