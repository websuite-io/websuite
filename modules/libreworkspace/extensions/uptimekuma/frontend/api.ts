import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die Verbindung zu Uptime Kuma - Gegenstück: `backend/api.py` dieser Erweiterung. */
export interface KumaSettings {
  url: string;
  has_key: boolean;
  apps: Record<string, string>;
}

const BASE = '/api/libreworkspace/uptimekuma';

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadKuma = () => json<KumaSettings>('');
export const saveKuma = (body: { url: string; key?: string; apps?: Record<string, string> }) =>
  json<KumaSettings>('', { method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }, body: JSON.stringify(body) });
export const testKuma = () => json<{ ok: boolean; detail: string; monitors: string[] }>('/test', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() } });
