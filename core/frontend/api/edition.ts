/**
 * Die Edition dieser Installation: Community oder Business.
 * Gegenstück: `core/backend/platform/edition.py`. Der Schlüssel selbst kommt nie zurück,
 * nur seine letzten vier Zeichen.
 */

import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

export type EditionName = 'community' | 'business';
/** Die zwei Business-Lizenzen: nur Updates, oder Updates mit Support-Tickets. */
export type EditionPlan = 'updates' | 'support';
/** Produktions- oder Testserver (Test läuft auf dem Stand von dev). */
export type EditionRole = 'production' | 'test';

export interface EditionStatus {
  edition: EditionName;
  plan: EditionPlan | null;
  customer: string | null;
  /** Ablaufdatum (ISO) oder `null`: läuft nicht ab. */
  expires: string | null;
  /** Kontakt und Antwortzeit - nur bei der Lizenz Support. */
  support: Record<string, string> | null;
  role: EditionRole;
  /** `file` (in den Einstellungen eingetragen) oder `env` (bei der Installation). */
  source: 'file' | 'env' | null;
  key_hint: string;
  /** Warum ein vorhandener Schlüssel nicht gilt: `invalid`, `expired`, `no_verifier`. */
  reason: 'invalid' | 'expired' | 'no_verifier' | null;
  server_id: string | null;
}

async function parse(response: Response): Promise<EditionStatus> {
  const parsed = await readJson<EditionStatus>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadEdition(): Promise<EditionStatus> {
  return parse(await apiFetch('/api/edition'));
}

/** Schlüssel eintragen und/oder die Rolle setzen. Verlangt eine frische Anmeldung (`http.ts` fragt danach). */
export async function saveEdition(body: { key?: string; role?: EditionRole }): Promise<EditionStatus> {
  return parse(
    await apiFetch('/api/edition', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(body)
    })
  );
}

export async function removeEditionKey(): Promise<EditionStatus> {
  return parse(await apiFetch('/api/edition', { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));
}
