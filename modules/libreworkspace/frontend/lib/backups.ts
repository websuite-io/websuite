/**
 * Die Sicherung von Libre Workspace - Gegenstück zu `backend/backups.py`.
 *
 * Wer in eine Sicherung hineinsieht, muss sich frisch angemeldet haben: dann
 * kommt `BackupError` mit `code === 'reauth_required'`, und die Seite zeigt den
 * Dialog zum erneuten Anmelden.
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

const BASE = '/api/libreworkspace/backups';

export interface BackupRun {
  date: string;
  /** `warning`: nur harmlose Meldungen (Datei während der Sicherung geändert, zweiter Lauf). */
  status: 'success' | 'warning' | 'error';
  errors: string[];
}

export interface BackupOverview {
  configured: boolean;
  enabled: boolean;
  running: boolean;
  target: string;
  encrypted: boolean;
  time: string;
  runs: BackupRun[];
  mounted: boolean;
  fresh: boolean;
  fresh_until: number;
}

export interface BackupArchive {
  name: string;
  time: string;
}

export interface BackupEntry {
  name: string;
  path: string;
  type: 'dir' | 'file' | 'link';
  size: number | null;
  mtime: string;
}

export interface RestoreJob {
  id: string;
  state: 'running' | 'done' | 'failed';
  target: string;
  beside: boolean;
  error?: string;
}

export interface AccessEntry {
  at: string;
  user: string;
  action: 'open' | 'search' | 'download' | 'restore' | 'run';
  archive: string;
  path: string;
  detail: string;
}

export class BackupError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly status: number
  ) {
    super(message);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  const body = await readJson<T & { code?: string }>(response);
  if (!response.ok) throw new BackupError(failureMessage(response, body), body?.code ?? '', response.status);
  return body as T;
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return call<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body ?? {})
  });
}

const query = (params: Record<string, string>) => new URLSearchParams(params).toString();

export const loadOverview = () => call<BackupOverview>('');
export const startBackup = () => post<{ started: boolean }>('/run');
export const loadArchives = (fresh = false) =>
  call<{ archives: BackupArchive[] }>(`/archives${fresh ? '?fresh=true' : ''}`).then((r) => r.archives);
export const browse = (archive: string, path: string) =>
  call<{ archive: string; path: string; entries: BackupEntry[] }>(`/browse?${query({ archive, path })}`);
export const search = (archive: string, q: string) =>
  call<{ hits: BackupEntry[]; complete: boolean }>(`/search?${query({ archive, q })}`);
export const restore = (archive: string, path: string) => post<RestoreJob>('/restore', { archive, path });
export const restoreStatus = (job: string) => call<RestoreJob>(`/restore/${encodeURIComponent(job)}`);
export const closeArchive = () => post<{ unmounted: boolean }>('/close');
export const loadLog = () => call<{ entries: AccessEntry[] }>('/log').then((r) => r.entries);
export const fileUrl = (archive: string, path: string) => `${BASE}/file?${query({ archive, path })}`;

/** „19.10.2026, data“ aus `2026-10-19-data`. */
export function archiveLabel(name: string): { date: string; part: string } {
  const match = /^(\d{4})-(\d{2})-(\d{2})-?(.*)$/.exec(name);
  if (!match) return { date: name, part: '' };
  return { date: `${match[3]}.${match[2]}.${match[1]}`, part: match[4] };
}

export function formatSize(bytes: number | null): string {
  if (bytes === null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${Math.round(bytes / 1024)} KB`;
  if (bytes < 1024 ** 3) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  return `${(bytes / 1024 ** 3).toFixed(1)} GB`;
}
