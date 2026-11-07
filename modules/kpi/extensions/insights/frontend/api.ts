/** Die Endpunkte der Erweiterung - `/api/kpi/insights` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface InsightsChart {
  name: string;
  title: string;
  /** Bar, Line, Area, Row, Donut, Funnel, Number, Table - oder eine Art, die nur Insights zeichnet. */
  chart_type: string;
  workbook: string;
  /** Die Dashboards (freigegeben für alle), auf denen das Diagramm liegt. */
  dashboards: string[];
  supported: boolean;
  /** „In Insights öffnen“ - eine fremde Adresse, nur über `safeWebUrl` verlinken. */
  url: string;
  /** Nur in den Einstellungen: vom Administrator freigegeben. */
  released?: boolean;
}

export interface InsightsDashboard {
  name: string;
  title: string;
  visibility: string;
  url: string;
  /** Die freigegebenen Diagramme darauf. */
  charts: string[];
}

export interface NumberColumn {
  column: string;
  value: number | string | null;
  previous: number | string | null;
  prefix: string;
  suffix: string;
  decimal: number | null;
  shorten: boolean;
}

export interface ChartData {
  name: string;
  title: string;
  chart_type: string;
  supported: boolean;
  columns: { name: string; type: string }[];
  rows: Record<string, unknown>[];
  truncated: boolean;
  /** Je Art die Achsen - siehe `normalize` in `backend/insights.py`. */
  config: {
    x?: string;
    y?: string[];
    stack?: boolean;
    area?: boolean;
    x_type?: string;
    label?: string;
    value?: string;
    max_slices?: number | null;
    columns?: NumberColumn[] | string[];
    better?: 'up' | 'down';
    comparison?: boolean;
  };
  url: string;
  can_export: boolean;
}

export interface InsightsSettings {
  webhook_url: string;
  /** Leer, bis es mit `showSecret()` (frische Anmeldung) geholt wird. */
  secret: string;
  alerts_received: number;
  last_alert_at: string | null;
  last_alert_title: string;
  last_error: string;
  insights_url: string;
  version: number;
  /** Ein Satz, wenn Insights nicht erreichbar oder nicht eingerichtet ist. */
  error: string;
  charts: InsightsChart[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/kpi/insights${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadCharts = () => call<{ charts: InsightsChart[]; insights_url: string; can_export: boolean }>('/charts');
export const loadDashboards = () => call<{ dashboards: InsightsDashboard[]; insights_url: string }>('/dashboards');

export function loadChartData(name: string, dashboard = '', filters = ''): Promise<ChartData> {
  const query = new URLSearchParams();
  if (dashboard) query.set('dashboard', dashboard);
  if (filters) query.set('filters', filters);
  const suffix = query.size ? `?${query}` : '';
  return call<ChartData>(`/chart/${encodeURIComponent(name)}/data${suffix}`);
}

/** Die Adresse der CSV-Datei - ein Link mit `download`, die Sitzung trägt das Recht. */
export function csvHref(name: string, dashboard = ''): string {
  const query = dashboard ? `?dashboard=${encodeURIComponent(dashboard)}` : '';
  return `/api/kpi/insights/chart/${encodeURIComponent(name)}/csv${query}`;
}

export const loadSettings = () => call<InsightsSettings>('/settings');
export const releaseCharts = (released: string[]) => call<InsightsSettings>('/settings/charts', 'PUT', { released });
export const showSecret = () => call<InsightsSettings>('/settings/secret/show', 'POST');
export const renewSecret = () => call<InsightsSettings>('/settings/secret', 'POST');
