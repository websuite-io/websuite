/** Die Endpunkte der Erweiterung - `/api/automationen/n8n` (`backend/api.py`), nur für Administratoren. */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface N8nSettings {
  connection_id: string;
  /** Adresse der gewählten Verbindung - zum Öffnen von n8n. */
  url: string;
  /** Ist der Zugang zur WebSuite in n8n schon angelegt? */
  has_credential: boolean;
}

async function call<T>(method: string, body?: unknown): Promise<T> {
  const response = await apiFetch('/api/automationen/n8n/settings', {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadN8nSettings = () => call<N8nSettings>('GET');

/** n8n auf diesem Server - aus den Apps des Systems (etwa Libre Workspace). */
export interface FoundN8n {
  label: string;
  url: string;
  origin: string;
  state: string;
  /** Gibt es schon eine Verbindung mit dieser Adresse? */
  connected: boolean;
}

export async function loadFoundN8n(): Promise<FoundN8n[]> {
  const response = await apiFetch('/api/automationen/n8n/found');
  const parsed = await readJson<{ apps: FoundN8n[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.apps;
}
export const saveN8nSettings = (connection_id: string) => call<N8nSettings>('PUT', { connection_id });

/** Ein eben installiertes n8n einrichten: Besitzer anlegen, API-Schlüssel ausstellen, verbinden. */
export async function setupN8n(url: string, account: { email: string; password: string }): Promise<N8nSettings> {
  const response = await apiFetch('/api/automationen/n8n/setup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ url, ...account })
  });
  const parsed = await readJson<N8nSettings>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
