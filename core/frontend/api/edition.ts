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
  /** Warum ein vorhandener Schlüssel nicht gilt - offline oder vom Lizenzserver (`grace_over`: zu lange nicht erreichbar). */
  reason: 'invalid' | 'expired' | 'no_verifier' | 'unknown' | 'revoked' | 'servers_max' | 'grace_over' | null;
  server_id: string | null;
  /** Die letzte Antwort des Lizenzservers - `null`, solange keiner eingerichtet ist. */
  online: { state: 'ok' | 'unreachable' | 'unknown' | 'revoked' | 'expired' | 'servers_max'; checked_at: string | null } | null;
  /** Nur Community: Business hat schon eine neuere Version - wann kommt sie hierher (14 Tage später)? */
  business_ahead: {
    version: string;
    security: boolean;
    business_since_days: number;
    community_in_days: number;
    community_at: string;
  } | null;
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

/** Diesen Server beim Lizenzserver abmelden (Umzug) - danach Community. Verlangt eine frische Anmeldung. */
export async function releaseServer(): Promise<EditionStatus> {
  return parse(await apiFetch('/api/edition/release', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } }));
}

/** Den Lizenzserver jetzt fragen - ändert nichts am Schlüssel. */
export async function checkEdition(): Promise<EditionStatus> {
  return parse(await apiFetch('/api/edition/check', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } }));
}

export async function removeEditionKey(): Promise<EditionStatus> {
  return parse(await apiFetch('/api/edition', { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));
}
