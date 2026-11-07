/**
 * Kanal und Updates des Servers. Gegenstück: `core/extensions/updates/backend/updates_api.py` (Erweiterung `core.updates`).
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export type Channel = 'alpha' | 'beta' | 'release';

export interface UpdateStatus {
  state: 'checking' | 'running' | 'done' | 'current' | 'waiting' | 'failed';
  message: string;
  target: string;
  at: string;
  scripts_outdated: boolean;
}

export interface UpdatesOverview {
  channel: Channel;
  auto: boolean;
  running: string | null;
  latest: string | null;
  reachable: boolean;
  newer: boolean;
  waiting: boolean;
  /** Ist dieser Server für Updates aus der App eingerichtet (`modulstack-update --setup-units`)? */
  managed: boolean;
  /** Läuft die App im Container? Dann ist ein Update ein neues Image, nicht `modulstack-update`. */
  container?: boolean;
  requested: boolean;
  status: UpdateStatus | null;
  /** Module, die die neueste Version nicht zulassen - nachts wartet der Core auf sie. */
  blocked_by?: { name: string; label: string; requires_core: string }[];
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadUpdates(refresh = false): Promise<UpdatesOverview> {
  return json(await apiFetch(`/api/updates${refresh ? '?refresh=true' : ''}`));
}

export async function saveUpdates(channel: Channel, auto: boolean): Promise<UpdatesOverview> {
  return json(
    await apiFetch('/api/updates', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ channel, auto })
    })
  );
}

export async function requestUpdate(): Promise<void> {
  await json(
    await apiFetch('/api/updates/run', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } })
  );
}
