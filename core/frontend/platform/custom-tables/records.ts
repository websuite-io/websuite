import { db } from '#core/api/db.ts';
import { applySteps, toSteps, type TableConfig, type TableState } from '#core/design/data-table/dataTable.ts';

/** Datensätze einer eigenen Tabelle - alles über `/api/db/t_<slug>`, mit den Gruppen der Tabelle am Server. */

export interface CustomRecordRow {
  id: string;
  number: number;
  display_id: string;
  title: string;
  user_id: number | null;
  created_at: string;
  updated_at: string;
  [field: `x_${string}`]: unknown;
}

function unwrap<T>(result: { data: T; error: { message: string } | null }): T {
  if (result.error) throw new Error(result.error.message);
  return result.data;
}

export async function loadRecordPage(table: string, state: TableState, config: TableConfig): Promise<{ rows: CustomRecordRow[]; total: number }> {
  const result = await applySteps(db.from(table).select('*', { count: 'exact' }), toSteps(state, config));
  if (result.error) throw new Error(result.error.message);
  return { rows: result.data as CustomRecordRow[], total: result.count ?? result.data.length };
}

export async function loadRecord(table: string, id: string): Promise<CustomRecordRow | null> {
  return unwrap(await db.from(table).select('*').eq('id', id).maybeSingle()) as CustomRecordRow | null;
}

export async function createRecord(table: string, values: Record<string, unknown>): Promise<CustomRecordRow> {
  return (unwrap(await db.from(table).insert(values).select()) as CustomRecordRow[])[0];
}

export async function updateRecord(table: string, id: string, patch: Record<string, unknown>): Promise<CustomRecordRow> {
  return (unwrap(await db.from(table).update(patch).eq('id', id).select()) as CustomRecordRow[])[0];
}

export async function deleteRecord(table: string, id: string): Promise<void> {
  unwrap(await db.from(table).delete().eq('id', id));
}
