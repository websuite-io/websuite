import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import { safeWebUrl } from '#core/design/safeHref.ts';

/**
 * Cockpit - Gegenstück: `backend/api.py` dieser Erweiterung. Einmal geladen, von Seite, Einstellung
 * und den Sprüngen auf der Seite „Gesundheit“ geteilt. Zugangsdaten gibt es hier nicht.
 */
export interface CockpitState {
  installed: boolean;
  active: boolean;
  listening: boolean;
  pcp: Record<'pmcd' | 'pmlogger' | 'pmproxy', boolean | null>;
}

export interface CockpitInfo {
  url: string;
  state: CockpitState | null;
  state_error: string;
}

export type CockpitArea = 'overview' | 'terminal' | 'services' | 'logs' | 'storage' | 'metrics';

/** Die Seiten in Cockpit, auf die die WebSuite springt. */
export const AREA_PATH: Record<CockpitArea, string> = {
  overview: '/system',
  terminal: '/system/terminal',
  services: '/system/services',
  logs: '/system/logs',
  storage: '/storage',
  metrics: '/metrics'
};

export type Status = 'ok' | 'down' | 'missing' | 'unknown';

export function status(info: CockpitInfo | null): Status {
  if (!info?.state) return 'unknown';
  if (!info.state.installed) return 'missing';
  return info.state.active && info.state.listening ? 'ok' : 'down';
}

export const STATUS_DOT: Record<Status, string> = {
  ok: 'bg-success',
  down: 'bg-destructive',
  missing: 'bg-muted-foreground/40',
  unknown: 'bg-muted-foreground/40'
};

/** Nur `https://` - was der Server speichert, wird hier noch einmal geprüft (`safeWebUrl`). */
export function areaUrl(url: string, area: CockpitArea): string | undefined {
  const base = safeWebUrl(url);
  if (!base || !base.startsWith('https://')) return undefined;
  return `${base.replace(/\/+$/, '')}${AREA_PATH[area]}`;
}

const BASE = '/api/libreworkspace/cockpit';
let current = $state<CockpitInfo | null>(null);
let pending: Promise<CockpitInfo | null> | null = null;

export const cockpit = {
  get info() {
    return current;
  },
  ensure(force = false): Promise<CockpitInfo | null> {
    if (pending && !force) return pending;
    pending = (async () => {
      const response = await apiFetch(BASE);
      const parsed = await readJson<CockpitInfo>(response);
      if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
      current = parsed;
      return parsed;
    })().catch((e) => {
      pending = null;
      throw e;
    });
    return pending;
  },
  async save(url: string): Promise<CockpitInfo> {
    const response = await apiFetch(BASE, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ url })
    });
    const parsed = await readJson<CockpitInfo>(response);
    if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
    current = parsed;
    pending = Promise.resolve(parsed);
    return parsed;
  }
};
