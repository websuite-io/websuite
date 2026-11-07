import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Verlauf je Feld und Papierkorb (Core 1.3.8) - `/api/history` und `/api/trash`
 * (`platform/records_api.py`). Eine Tabelle schaltet beides im Modul ein (`Table(history=True,
 * trash=True)`); gelesen wird nur, was das Konto an Zeile und Spalte sehen darf.
 */

export type ChangeAction = 'created' | 'changed' | 'deleted' | 'restored';
export type ChangeVia = 'ui' | 'api' | 'mcp' | 'import' | 'automation' | 'restore' | 'system';

export interface ChangeEntry {
  id: number;
  at: string;
  action: ChangeAction;
  /** Spalte (`phone_number`) oder Zusatzfeld (`x_…`); leer bei angelegt/gelöscht/wiederhergestellt. */
  field: string;
  /** Name des Felds vom Server (Zusatzfeld in der Sprache des Kontos, sonst der Name am Modell). */
  label: string;
  old: string;
  new: string;
  actor: string;
  via: ChangeVia;
}

export interface TrashTable {
  name: string;
  label: string;
  module: string;
  count: number;
}

export interface TrashOverview {
  tables: TrashTable[];
  trash_days: number;
  history_days: number;
  admin: boolean;
}

export interface TrashRow {
  id: string;
  label: string;
  deleted_at: string;
  deleted_by: string;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || body === null) throw new Error(failureMessage(response, body));
  return body;
}

const send = (path: string, method: string, body: unknown) =>
  apiFetch(path, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body)
  });

const enc = encodeURIComponent;

export async function loadHistory(table: string, id: string, before?: number) {
  const query = new URLSearchParams({ limit: '50' });
  if (before) query.set('before', String(before));
  return parsed<{ entries: ChangeEntry[]; more: boolean; days: number }>(
    await apiFetch(`/api/history/${enc(table)}/${enc(id)}?${query}`)
  );
}

export const loadTrash = async () => parsed<TrashOverview>(await apiFetch('/api/trash'));

export async function loadTrashRows(table: string, offset = 0) {
  return parsed<{ rows: TrashRow[]; total: number }>(await apiFetch(`/api/trash/${enc(table)}?offset=${offset}&limit=50`));
}

export const restoreRows = async (table: string, ids: string[]) =>
  parsed<{ restored: number }>(await send(`/api/trash/${enc(table)}/restore`, 'POST', { ids }));

export const purgeRows = async (table: string, ids: string[]) =>
  parsed<{ deleted: number }>(await send(`/api/trash/${enc(table)}/purge`, 'POST', { ids }));

export const emptyTrash = async (table?: string) =>
  parsed<{ deleted: number }>(await send('/api/trash/empty', 'POST', table ? { table } : {}));

export const saveRetention = async (values: { trash_days?: number; history_days?: number }) =>
  parsed<TrashOverview>(await send('/api/trash/settings', 'PUT', values));
