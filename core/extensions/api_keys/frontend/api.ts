/**
 * Einen Schlüssel anlegen - Erweiterung `core.api_keys` (`backend/keys_api.py`). Liste und Widerrufen
 * sind im Core (`#core/api/keys.ts`).
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { AccessKey, KeyScope } from '#core/api/keys.ts';

/** Das Geheimnis steht nur in dieser Antwort - danach nie wieder. */
export async function createKey(name: string, scope: KeyScope): Promise<AccessKey & { secret: string }> {
  const response = await apiFetch('/api/api-keys', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ name, scope })
  });
  if (!response.ok) throw new Error(failureMessage(response, await readJson(response)));
  return response.json();
}
