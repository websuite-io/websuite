/** Die Endpunkte der Erweiterung - `/api/automationen/activepieces` (`backend/api.py`), nur für Administratoren. */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface ActivepiecesSettings {
  connection_id: string;
  /** Adresse der gewählten Verbindung - zum Öffnen von Activepieces. */
  url: string;
  /** Ist der Zugang zur WebSuite in Activepieces schon angelegt? */
  has_credential: boolean;
}

async function call<T>(method: string, body?: unknown): Promise<T> {
  const response = await apiFetch('/api/automationen/activepieces/settings', {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadActivepiecesSettings = () => call<ActivepiecesSettings>('GET');
export const saveActivepiecesSettings = (connection_id: string) => call<ActivepiecesSettings>('PUT', { connection_id });

/** Activepieces auf diesem Server - aus den Apps des Systems (etwa Libre Workspace). */
export interface FoundActivepieces {
  label: string;
  url: string;
  origin: string;
  state: string;
  /** Gibt es schon eine Verbindung mit dieser Adresse? */
  connected: boolean;
}

export async function loadFoundActivepieces(): Promise<FoundActivepieces[]> {
  const response = await apiFetch('/api/automationen/activepieces/found');
  const parsed = await readJson<{ apps: FoundActivepieces[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.apps;
}

/** Ein eben installiertes Activepieces einrichten: erstes Konto anlegen, verbinden. */
export async function setupActivepieces(url: string, account: { email: string; password: string }): Promise<ActivepiecesSettings> {
  const response = await apiFetch('/api/automationen/activepieces/setup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ url, ...account })
  });
  const parsed = await readJson<ActivepiecesSettings>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
