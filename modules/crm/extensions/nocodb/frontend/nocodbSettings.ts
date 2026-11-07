import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { ExternalColumn } from './data';

/**
 * NocoDB in den Einstellungen des CRM (`modules/crm/backend/api.py`). Die
 * Zugangsdaten liegen als Verbindung im Core - hier steht nur deren `id`.
 */

export interface NocoTable {
  id: string;
  title: string;
  columns: ExternalColumn[];
  rows: number;
  position: number;
  enabled: boolean;
  label: string;
  in_sidebar: boolean;
  people: boolean;
  /** Beim letzten „Tabellen aktualisieren“ dazugekommen. */
  new?: boolean;
  /** In NocoDB nicht mehr da. */
  gone?: boolean;
}

export interface SyncReport {
  rows: number;
  created: { organizations: number; contacts: number; rows?: number };
  updated: number;
  unchanged: number;
  conflicts: string[];
  errors: string[];
  phones_skipped: number;
  status_unmapped?: Record<string, number>;
  linked: Record<string, [number, number]>;
  /** Neue Organisationen, deren KontaktID schon vergeben war - sie kamen hinten an. */
  numbers_taken?: { name: string; wanted: string; got: string }[];
}

export interface SyncState {
  state: 'idle' | 'running' | 'done' | 'failed';
  started_at?: string;
  finished_at?: string;
  error?: string;
  report?: SyncReport;
}

export interface NocoSettings {
  connection_id: string;
  base_id: string;
  people_table: string;
  tables: NocoTable[];
  /** Wie sie gilt: Vorgabe, darüber die Einstellungen. */
  mapping: NocoMapping;
  /** Die Status des CRM, die man zuordnen kann. */
  statuses: string[];
  /** Abgleich nach Zeitplan in Minuten; 0 = nur von Hand. */
  interval_minutes: number;
  /** Status-Änderungen im CRM nach NocoDB zurückschreiben. */
  write_back: boolean;
  from_environment: boolean;
  sync: SyncState;
}

/** CRM-Feld (`contact.role`) -> Spalte der Personentabelle; Status in NocoDB -> Status im CRM. */
export interface NocoMapping {
  fields: Record<string, string>;
  status: Record<string, string>;
}

export interface NocoChange {
  connection_id?: string;
  base_id?: string;
  people_table?: string;
  tables?: Record<string, Partial<Pick<NocoTable, 'enabled' | 'label' | 'in_sidebar'>>>;
  mapping?: NocoMapping;
  interval_minutes?: number;
  write_back?: boolean;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export const loadNocoSettings = async () => parsed<NocoSettings>(await apiFetch('/api/crm/nocodb'));
export const saveNocoSettings = async (change: NocoChange) =>
  parsed<NocoSettings>(await apiFetch('/api/crm/nocodb', json('PUT', change)));
export const discoverTables = async () => parsed<NocoSettings>(await apiFetch('/api/crm/nocodb/discover', json('POST')));
export const startSync = async () => parsed<SyncState>(await apiFetch('/api/crm/nocodb/sync', json('POST')));
export const loadSync = async () => parsed<SyncState>(await apiFetch('/api/crm/nocodb/sync'));
