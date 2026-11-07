import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Die Werte des Servers - Gegenstück: `modules/dashboard/backend/api.py`. Echte Daten. */
export interface SystemInfo {
  host: string;
  os: string;
  cpu: { cores: number | null; load: number[] | null };
  memory: { total: number; available: number | null } | null;
  disk: { total: number; used: number; free: number };
  uptime: number;
  python: string;
  core: string;
  services: { name: string; label: string; ok: boolean; module?: boolean }[];
}

export async function loadSystem(): Promise<SystemInfo> {
  const response = await apiFetch('/api/dashboard/system');
  const parsed = await readJson<SystemInfo>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export function percent(part: number, whole: number): number {
  return whole > 0 ? Math.round((part / whole) * 100) : 0;
}

export function duration(seconds: number): string {
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d) return `${d} T ${h} Std`;
  if (h) return `${h} Std ${m} Min`;
  return `${m} Min`;
}
