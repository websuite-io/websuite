import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Gegenstück: `backend/api.py` (`/api/dashboard/calendar/calendars` und `/settings`, nur Administratoren). */
export interface Calendar {
  value: string;
  label: string;
  connection: string;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`/api/dashboard/calendar${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Alle Kalender (ein Administrator sieht alle) und welche davon alle Konten sehen. */
export async function loadSharing(): Promise<{ calendars: Calendar[]; shared: string[] }> {
  const [{ calendars }, { shared }] = await Promise.all([
    call<{ calendars: Calendar[] }>('/calendars'),
    call<{ shared: string[] }>('/settings')
  ]);
  return { calendars, shared };
}

export async function saveSharing(shared: string[]): Promise<string[]> {
  const body = await call<{ shared: string[] }>('/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ shared })
  });
  return body.shared;
}
