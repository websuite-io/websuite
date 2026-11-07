/** Die Endpunkte der Erweiterung - `/api/crm/frappe` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export type Kind = 'organization' | 'contact' | 'deal' | 'activity';

export interface FrappeCrmSettings {
  connection_id: string;
  interval_minutes: number;
  last_sync_at: string | null;
  last_error: string;
  last_report: Partial<Record<Kind, number>> & {
    pulled?: number;
    queued?: number;
    /** Sätze, die Frappe abgelehnt hat - der Abgleich läuft trotzdem weiter. */
    rejected?: number;
    examples?: { kind: Kind; id: string; display_id: string; name: string; error: string }[];
  };
  pending: number;
  mirrored: Record<Kind, number>;
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/crm/frappe${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadFrappeCrmSettings = () => call<FrappeCrmSettings>('/settings');
export const saveFrappeCrmSettings = (values: Partial<Pick<FrappeCrmSettings, 'connection_id' | 'interval_minutes'>>) =>
  call<FrappeCrmSettings>('/settings', 'PUT', values);
export const syncNow = () =>
  call<FrappeCrmSettings & { run: { state: string; result?: string; error?: string } }>('/sync', 'POST');
/** Wo der Satz in Frappe CRM steht - leer, solange er noch nicht dort ist. */
export const frappeCrmLink = (kind: Kind, recordId: string) =>
  call<{ url: string; linked: boolean }>(`/link?kind=${kind}&record_id=${encodeURIComponent(recordId)}`);
