/**
 * Eigene Zugänge für API und MCP - auflisten und widerrufen (Core, geht immer). Anlegen bringt die
 * Erweiterung `core.api_keys` (`core/extensions/api_keys/frontend/api.ts`).
 *
 * Nur mit Sitzung: ein Schlüssel kann keine weiteren Schlüssel ausstellen
 * (siehe `core/backend/platform/access.py`).
 */

import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

export type KeyScope = 'read' | 'write';

export interface AccessKey {
  id: string;
  name: string;
  /** `key` - selbst angelegt; `oauth` - ein verbundener Dienst wie claude.ai. */
  kind: 'key' | 'oauth';
  scope: KeyScope;
  prefix: string;
  client: string | null;
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
  /** Ruht: dem Konto fehlt das Recht „Daten exportieren“ (`core.export`) - der Zugang gilt nicht. */
  paused?: boolean;
}

export interface KeyOverview {
  keys: AccessKey[];
  api_url: string;
  mcp_url: string;
  /** Ob `MODULSTACK_PUBLIC_URL` gesetzt ist - sonst kennt der Server nur localhost. */
  public_url_configured: boolean;
}

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  return apiFetch(`/api/keys${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
}

async function detail(response: Response): Promise<string> {
  return failureMessage(response, await readJson(response));
}

export async function loadKeys(): Promise<KeyOverview> {
  const response = await send('GET', '');
  if (!response.ok) throw new Error(await detail(response));
  return response.json();
}

export async function revokeKey(id: string): Promise<void> {
  const response = await send('DELETE', `/${id}`);
  if (!response.ok) throw new Error(await detail(response));
}
