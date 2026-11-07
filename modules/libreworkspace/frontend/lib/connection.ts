import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Wo Libre Workspace ist - Gegenstück: `GET`/`PUT /connection` und
 * `POST /connection/test` in `modules/libreworkspace/backend/api.py`.
 * Den Schlüssel gibt der Server nie zurück, nur ob einer da ist.
 */
export interface Connection {
  url: string;
  portal_url: string;
  has_key: boolean;
  default_url: string;
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadConnection(): Promise<Connection> {
  return json(await apiFetch('/api/libreworkspace/connection'));
}

export async function saveConnection(values: { url: string; portal_url: string; key: string }): Promise<Connection> {
  return json(
    await apiFetch('/api/libreworkspace/connection', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(values)
    })
  );
}

export async function testConnection(): Promise<{ ok: boolean; detail: string }> {
  return json(
    await apiFetch('/api/libreworkspace/connection/test', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken() }
    })
  );
}
