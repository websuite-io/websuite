import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Das Modul im Browser - Gegenstück: `modules/demo/backend/api.py`. */

export interface DemoAccount {
  role: 'admin' | 'team' | 'portal';
  username: string;
  password: string;
}

export interface DemoRun {
  module: string;
  label: string;
  ok: boolean;
  result: string;
}

export interface DemoProvider {
  module: string;
  label: string;
  enabled: boolean;
}

export interface DemoState {
  demo: boolean;
  nightly?: boolean;
  reset_hour?: number;
  login_hint?: boolean;
  password_from_env?: boolean;
  generated_at?: string | null;
  last_run?: DemoRun[];
  providers?: DemoProvider[];
  accounts?: DemoAccount[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/demo${path}`, {
    method,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await readJson<T>(response);
  if (!response.ok) throw new Error(failureMessage(response, data));
  return data as T;
}

export const getState = () => call<DemoState>('/state');
export const saveSettings = (body: { nightly?: boolean; reset_hour?: number; login_hint?: boolean }) =>
  call<DemoState>('/settings', 'PUT', body);
export const generate = () => call<DemoState>('/generate', 'POST');
export const resetAll = () => call<DemoState>('/reset', 'POST');
export const renewPasswords = () => call<DemoState>('/passwords', 'POST');
export const getInfo = () => call<{ demo: boolean; nightly?: boolean; reset_hour?: number }>('/info');
export const getLoginAccounts = () => call<{ accounts: DemoAccount[] }>('/login');
