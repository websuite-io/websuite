import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Gegenstück: `backend/api.py` (`/api/dashboard/nextcloud/boards` und `/settings`, nur Administratoren). */
export interface Board {
  value: string;
  label: string;
  connection: string;
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`/api/dashboard/nextcloud${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Alle Boards (ein Administrator sieht alle) und welche davon alle Konten sehen. */
export async function loadSharing(): Promise<{ boards: Board[]; shared: string[] }> {
  const [{ boards }, { shared }] = await Promise.all([
    call<{ boards: Board[] }>('/boards'),
    call<{ shared: string[] }>('/settings')
  ]);
  return { boards, shared };
}

export async function saveSharing(shared: string[]): Promise<string[]> {
  const body = await call<{ shared: string[] }>('/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ shared })
  });
  return body.shared;
}
