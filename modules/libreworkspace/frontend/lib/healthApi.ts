import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';
import type { AppHealthState } from './api';

/**
 * Die Seite „Gesundheit“ (Server 0.1.3) - Gegenstück: `modules/libreworkspace/backend/health_api.py`,
 * dahinter die Erweiterung auf dem Server (`server/websuite/api/health_detail.py`).
 */

export type PartState = 'up' | 'trouble' | 'down';

export interface HealthPart {
  name: string;
  kind: 'container' | 'unit';
  state: PartState;
  raw_state: string;
  status: string;
  health: 'healthy' | 'unhealthy' | 'starting' | 'none' | string;
  restarts: number | null;
  started_at: string | null;
  image: string;
}

export interface HealthApp {
  id: string;
  name: string;
  health: AppHealthState;
  url: string;
  parts: HealthPart[];
}

export interface ServerDisk {
  device: string;
  mountpoint: string;
  fstype: string;
  total_bytes: number;
  used_bytes: number;
  free_bytes: number;
  percent: number;
}

export interface ServerValues {
  ram: { total_mb: number; available_mb: number; used_mb: number; percent: number } | null;
  swap: { total_mb: number; used_mb: number; percent: number } | null;
  disks: ServerDisk[];
  load: { one: number; five: number; fifteen: number; cores: number } | null;
  uptime_seconds: number | null;
  reboot: { required: boolean; packages: string[] };
  updates: number | null;
}

export interface HealthSettings {
  every: number;
  warn: number;
  critical: number;
}

export interface Outage {
  id: number;
  app: string;
  app_name: string;
  part: string;
  kind: string;
  state: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number | null;
  open: boolean;
}

/** Ein Monitor von außen (Erweiterung `libreworkspace.uptimekuma`). */
export interface Monitor {
  source: string;
  name: string;
  app: string;
  state: 'up' | 'down' | 'pending' | 'maintenance';
  type: string;
  url: string;
  response_ms: number | null;
}

export interface HealthOverview {
  checked_at: string;
  apps: HealthApp[];
  system: HealthPart[];
  server: ServerValues | null;
  settings: HealthSettings;
  open_outages: Outage[];
  monitors: Monitor[];
  /** Quellen der Monitore, die gerade nicht antworten. */
  monitor_errors: string[];
  is_staff: boolean;
  legacy?: boolean;
}

export interface Availability {
  app: string;
  name: string;
  availability: Record<'24h' | '7d' | '30d' | '90d', number>;
  count: number;
  open: number;
  longest_seconds: number;
  mean_seconds: number;
  part_outages: number;
}

export interface OutagesResponse {
  outages: Outage[];
  availability: Availability[];
  windows: ('24h' | '7d' | '30d' | '90d')[];
  settings: HealthSettings;
}

export interface Check {
  id: string;
  /** `null` heißt: nur zur Auskunft, kein Urteil. */
  ok: boolean | null;
  value: string;
  detail: string;
}

export interface CheckedPart extends HealthPart {
  checks: Check[];
  logs: string[];
  logs_read: boolean;
}

export interface AppCheck {
  checked_at: string;
  lines: number;
  app: { id: string; name: string; health: AppHealthState; url: string };
  checks: Check[];
  parts: CheckedPart[];
  server: ServerValues | null;
  outages: Outage[];
  /** Fertig zum Kopieren - wird nie von selbst an eine KI geschickt. */
  prompt: string;
}

const BASE = '/api/libreworkspace/health';

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadHealthOverview = () => json<HealthOverview>('');
export const loadOutages = (app = '') => json<OutagesResponse>(`/outages${app ? `?app=${encodeURIComponent(app)}` : ''}`);
export const saveHealthSettings = (values: Partial<HealthSettings>) =>
  json<HealthSettings>('/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(values)
  });
export const checkApp = (id: string, lines = 20) =>
  json<AppCheck>(`/apps/${encodeURIComponent(id)}/check?lines=${lines}`);

/** Der Bericht als Datei: geholt mit der Sitzung (frische Anmeldung fragt `apiFetch`), dann gespeichert. */
export async function downloadReport(id: string, lines = 20): Promise<void> {
  const response = await apiFetch(`${BASE}/apps/${encodeURIComponent(id)}/report?lines=${lines}`);
  if (!response.ok) {
    const parsed = await readJson<unknown>(response);
    throw new Error(failureMessage(response, parsed));
  }
  const blob = await response.blob();
  const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? `bericht-${id}.md`;
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// --- Daten aus dem System (Server 0.1.5) - Gegenstück: `server/websuite/api/system_health.py` ---

export type DiskState = 'ok' | 'warning' | 'failed' | 'unknown';

export interface SmartDisk {
  device: string;
  model: string;
  state: DiskState;
  temperature: number | null;
  power_on_hours: number | null;
  wear_percent: number | null;
  problems: Record<string, number>;
  capacity_bytes: number | null;
}

export interface RaidArray {
  name: string;
  level: string;
  state: string;
  devices: string[];
  status: string;
  sync: string;
  health: 'ok' | 'warning' | 'failed';
}

export interface LogicalVolume {
  name: string;
  group: string;
  attr: string;
  size_bytes: number | null;
  data_percent: number | null;
  health: 'ok' | 'warning' | 'failed';
}

export interface UpdatePackage {
  name: string;
  version: string;
  from: string;
  security: boolean;
}

export interface FailedUnit {
  unit: string;
  description: string;
  active: string;
  sub: string;
}

export interface Timer {
  unit: string;
  activates: string;
  next: string | null;
  last: string | null;
}

export interface CockpitState {
  installed: boolean;
  active: boolean;
  listening: boolean;
  pcp: Record<'pmcd' | 'pmlogger' | 'pmproxy', boolean | null>;
}

export interface SystemData {
  checked_at: string;
  smart: { available: boolean; disks: SmartDisk[] };
  raid: { available: boolean; arrays: RaidArray[] };
  lvm: { available: boolean; volumes: LogicalVolume[] };
  updates: { available: boolean; count: number | null; security: number | null; packages: UpdatePackage[]; truncated: boolean };
  units: { failed: { available: boolean; units: FailedUnit[] }; timers: { available: boolean; timers: Timer[] } };
  cockpit: CockpitState;
}

export type HistoryRange = '1h' | '24h' | '7d';

export interface HistoryPoint {
  t: string;
  cpu: number | null;
  load: number | null;
  mem: number | null;
  disk_read: number | null;
  disk_write: number | null;
  net_in: number | null;
  net_out: number | null;
}

export interface History {
  /** `null`: kein PCP auf dem Server - dann gibt es nur die eigene Messung. */
  source: 'pmproxy' | 'pmlogger' | null;
  range: HistoryRange;
  step: number;
  points: HistoryPoint[];
}

export const loadSystemData = () => json<SystemData>('/system');
export const loadHistory = (range: HistoryRange) => json<History>(`/history?range=${range}`);
