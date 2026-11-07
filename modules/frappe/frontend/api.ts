/** Die Endpunkte des Moduls - `/api/frappe` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface FrappeApp {
  name: string;
  title: string;
  version: string;
  branch: string;
  /** Die Oberfläche der App (`/helpdesk`), leer ohne eigene. */
  url: string;
}

export interface FrappeRequirement {
  /** `tickets.helpdesk` */
  module: string;
  label: string;
  enabled: boolean;
  /** `installed`: `null`, solange es keine Verbindung gibt. */
  apps: { name: string; installed: boolean | null }[];
}

export interface FrappeStatus {
  connection_id: string;
  configured: boolean;
  ok: boolean;
  error: string;
  user: string;
  desk_url: string;
  frappe_version: string;
  apps: FrappeApp[];
  requirements: FrappeRequirement[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/frappe${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadFrappeStatus = () => call<FrappeStatus>('/status');
export const chooseFrappeConnection = (connection_id: string) =>
  call<FrappeStatus>('/settings', 'PUT', { connection_id });
