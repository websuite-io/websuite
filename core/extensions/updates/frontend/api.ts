/**
 * Kanal und Updates des Servers. Gegenstück: `core/extensions/updates/backend/updates_api.py` (Erweiterung `core.updates`).
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die vier Stränge seit 7.11.2026 - Alpha (intern), Beta (Testserver), Business (zuerst), Community (14 Tage später). */
export type Channel = 'alpha' | 'beta' | 'business' | 'community';

export interface UpdateStatus {
  state: 'checking' | 'running' | 'done' | 'current' | 'waiting' | 'failed';
  message: string;
  target: string;
  at: string;
  scripts_outdated: boolean;
}

/** Woher nachts ein Update kommt: gleich hier oder erst, wenn der Testserver es hatte. */
export type Way = 'direct' | 'test';
export interface Policy {
  security: Way;
  features: Way;
}

export interface UpdatesOverview {
  channel: Channel;
  auto: boolean;
  policy?: Policy;
  /** „Über den Testserver“ einstellbar - nur auf dem Business-Produktivserver. */
  policy_allowed?: boolean;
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
  /** Die wählbaren Kanäle: Beta nur auf dem Business-Testserver, Alpha nur intern (bei der Installation gewählt). */
  channels?: Channel[];
  /** Was auf dem Testserver läuft (nur auf dem Produktivserver mit Business-Schlüssel). */
  test_server?: { version: string; channel: Channel | null; last_seen: string; adoptable: boolean } | null;
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadUpdates(refresh = false): Promise<UpdatesOverview> {
  return json(await apiFetch(`/api/updates${refresh ? '?refresh=true' : ''}`));
}

export async function saveUpdates(channel: Channel, auto: boolean, policy?: Partial<Policy>): Promise<UpdatesOverview> {
  return json(
    await apiFetch('/api/updates', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(policy ? { channel, auto, policy } : { channel, auto })
    })
  );
}

/** Genau die Version des Testservers hier einspielen. */
export async function adoptVersion(version: string): Promise<void> {
  await json(
    await apiFetch('/api/updates/adopt', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ version })
    })
  );
}

export async function requestUpdate(): Promise<void> {
  await json(
    await apiFetch('/api/updates/run', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } })
  );
}
