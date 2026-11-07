import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Was die App „Server“ liest - Gegenstück: `modules/libreworkspace/backend/api.py`,
 * weitergereicht von der Erweiterung auf dem Server von Libre Workspace. Die
 * Formen stammen aus dem WebSuite-Frontend (`src/lib/api/client.ts`).
 */

export type AppAction = 'install' | 'uninstall' | 'update' | 'rebuild';

export interface InstallableApp {
  id: string;
  name: string;
  description: string;
  source: 'module' | 'addon';
  installed: boolean;
  system_module: boolean;
  homepage: string;
  version: string;
  icon_url: string;
  actions: AppAction[];
  busy: boolean;
  last_task: { filename: string; exit_code: number; success: boolean } | null;
}

export interface AppsResponse {
  apps: InstallableApp[];
  installed_count: number;
  can_manage: boolean;
  catalog_loaded: boolean;
  catalog_error: string | null;
}

export type AppHealthState = 'running' | 'degraded' | 'stopped' | 'failed' | 'unknown';

export interface AppHealth {
  health: AppHealthState;
  detail: { name: string; kind: 'container' | 'service'; state: string; status?: string }[];
}

export interface Disk {
  name: string;
  mountpoint: string;
  used_gib: number;
  total_gib: number;
  used_percent: number;
}

export interface SystemStatus {
  cpu_percent: number | null;
  ram: { percent: number; used_gib: number; total_gib: number } | null;
  disks: Disk[];
  primary_disk: Disk | null;
  /** Ob der Server Aufgaben überhaupt ausführt - und wenn nicht, warum. */
  tasks?: { runs: boolean; reason: string | null };
}

export type TaskStatus = 'queued' | 'running' | 'completed';

export interface TaskSummary {
  id: string;
  name: string;
  status: TaskStatus;
  success: boolean | null;
  created_at: string | null;
  kind: 'app' | 'system';
  app_id: string | null;
  cancelled: boolean;
}

async function get<T>(path: string): Promise<T> {
  const response = await apiFetch(`/api/libreworkspace${path}`);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

/** Das Symbol einer App - aus der Erweiterung, durchgereicht für alle Angemeldeten. */
export const appIconUrl = (appId: string) => `/api/libreworkspace-icons/${encodeURIComponent(appId)}`;

export const loadInfo = () => get<{ configured: boolean; is_staff: boolean; portal_url: string }>('/info');
export const loadStatus = () => get<SystemStatus>('/status');
export const loadApps = (catalog = false) => get<AppsResponse>(`/apps${catalog ? '?load_catalog=true' : ''}`);
export const loadHealth = () => get<{ apps: Record<string, AppHealth> }>('/apps/health');
export const loadTasks = () => get<{ tasks: TaskSummary[] }>('/tasks');
