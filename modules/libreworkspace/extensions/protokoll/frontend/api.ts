import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Das Protokoll des Servers - Gegenstück: `backend/api.py` dieser Erweiterung. Nur lesen. */
export type Range = 'today' | 'yesterday' | 'week' | 'month';
export type Kind = 'user' | 'service' | 'container';

export interface ProtocolStatus {
  audit: boolean;
  locked: boolean;
  sudo_io: boolean;
  days: number | null;
  configured: boolean;
}

export interface Login {
  time: string;
  via: 'ssh' | 'cockpit';
  ok: boolean;
  method: string;
  user: string;
  from: string;
}

export interface Command {
  time: string;
  user: string;
  as: string;
  kind: Kind;
  command: string;
  exe: string;
  cwd: string;
  tty: string;
  session: string;
  ok: boolean;
  exit: string;
}

export interface Session {
  id: string;
  time: string;
  user: string;
  as: string;
  tty: string;
  cwd: string;
  command: string;
}

export interface SessionText {
  id: string;
  text: string;
  truncated: boolean;
}

const BASE = '/api/libreworkspace/protokoll';

async function json<T>(path: string): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

function query(values: Record<string, string>): string {
  const params = new URLSearchParams(Object.entries(values).filter(([, v]) => v));
  return params.size ? `?${params}` : '';
}

export const loadStatus = () => json<ProtocolStatus>('/status');
export const loadLogins = (range: Range, user: string) =>
  json<{ available: boolean; logins: Login[]; truncated?: boolean }>(`/logins${query({ range, user })}`);
export const loadCommands = (range: Range, user: string, kind: Kind | '') =>
  json<{ available: boolean; commands: Command[]; truncated?: boolean }>(`/commands${query({ range, user, kind })}`);
export const loadSessions = (user: string) =>
  json<{ available: boolean; sessions: Session[]; truncated?: boolean }>(`/sessions${query({ user })}`);
export const loadSession = (id: string) =>
  json<SessionText>(`/sessions/${id.split('/').map(encodeURIComponent).join('/')}`);

/**
 * CSV für den Export - Semikolon, Anführungszeichen verdoppelt, und was eine Tabellenkalkulation
 * als Formel läse (`=`, `+`, `-`, `@`, Tab, CR), bekommt ein `'` davor.
 */
export function toCsv(header: string[], rows: (string | number | boolean | null | undefined)[][]): string {
  const cell = (value: unknown) => {
    let text = value == null ? '' : String(value);
    if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`;
    return `"${text.replaceAll('"', '""')}"`;
  };
  return [header, ...rows].map((row) => row.map(cell).join(';')).join('\r\n') + '\r\n';
}

export function download(name: string, text: string): void {
  const url = URL.createObjectURL(new Blob(['﻿', text], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
