import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Das Modul KPI im Browser - Gegenstück: `modules/kpi/backend/api.py`, gerechnet in `core/backend/platform/event_query.py`. */

export type InsightType = 'timeseries' | 'funnel' | 'duration' | 'frequency' | 'rows';
export type Op = 'eq' | 'neq' | 'contains' | 'gt' | 'lt' | 'exists';

export interface Filter {
  key: string;
  op: Op;
  value?: string;
}

export interface Step {
  kind: string;
  /** `subject` (Bezug) oder `prop:<feld>` - woran sich die Schritte eines Vorgangs erkennen. */
  case?: string;
  label?: string;
  filters?: Filter[];
}

export interface Spec {
  type: InsightType;
  days: number;
  kinds?: string[];
  filters?: Filter[];
  interval?: 'hour' | 'day' | 'week' | 'month';
  metric?: 'count' | 'sum' | 'avg' | 'min' | 'max' | 'unique';
  field?: string;
  group_by?: string;
  steps?: Step[];
  window_days?: number;
  from?: Step;
  to?: Step;
  case?: string;
  limit?: number;
}

export interface KindInfo {
  kind: string;
  source: string;
  count: number;
  last_at: string;
  fields: string[];
}

export interface Insight {
  id: string;
  name: string;
  spec: Spec;
  shared: boolean;
  mine: boolean;
  updated_at: string;
}

// Ergebnisse je Baustein.
export interface SeriesResult { buckets: string[]; series: { group: string; values: (number | null)[] }[]; rows: number; truncated: boolean }
export interface FunnelResult { steps: { label: string; count: number; of_first: number; of_previous: number }[]; truncated: boolean }
export interface DurationResult {
  count: number; open: number; avg_s: number | null; median_s: number | null; p90_s: number | null; max_s: number | null;
  histogram: { upto_s: number | null; count: number }[]; longest: { case: string; seconds: number }[]; truncated: boolean;
}
export interface FrequencyResult {
  cases: number; total: number; distribution: { times: number; cases: number }[]; top: { case: string; count: number }[]; truncated: boolean;
}
export interface RowsResult {
  rows: { at: string; kind: string; source: string; subject_type: string; subject_id: string; actor_id: number | null; properties: Record<string, unknown> }[];
  total: number; truncated: boolean;
}
export type Result = SeriesResult | FunnelResult | DurationResult | FrequencyResult | RowsResult;

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const send = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export const loadKinds = async () => json<{ kinds: KindInfo[]; people: boolean }>(await apiFetch('/api/kpi/kinds'));
export interface Template {
  id: string;
  module: string;
  /** Schlüssel für `t()` - der Name, den die Auswertung bekommt. */
  name_key: string;
  spec: Spec;
}

/** Vorlagen für die eingeschalteten Module (`backend/templates.py`). */
export const loadTemplates = async () =>
  (await json<{ templates: Template[] }>(await apiFetch('/api/kpi/templates'))).templates;

export const runQuery = async (spec: Spec) => json<Result>(await apiFetch('/api/kpi/query', send('POST', spec)));
export const loadInsights = async () => (await json<{ insights: Insight[] }>(await apiFetch('/api/kpi/insights'))).insights;
export const loadInsight = async (id: string) =>
  json<Insight & { result: Result }>(await apiFetch(`/api/kpi/insights/${encodeURIComponent(id)}`));
export const createInsight = async (name: string, spec: Spec, shared = true) =>
  json<Insight>(await apiFetch('/api/kpi/insights', send('POST', { name, spec, shared })));
export const updateInsight = async (id: string, name: string, spec: Spec, shared = true) =>
  json<Insight>(await apiFetch(`/api/kpi/insights/${encodeURIComponent(id)}`, send('PUT', { name, spec, shared })));
export const deleteInsight = async (id: string) =>
  json<{ ok: boolean }>(await apiFetch(`/api/kpi/insights/${encodeURIComponent(id)}`, send('DELETE')));

/** Sekunden lesbar: „45 s“, „12 min“, „3,5 h“, „2,1 Tage“. */
export function formatSeconds(seconds: number | null | undefined, locale: string): string {
  if (seconds == null) return '–';
  const n = (value: number) => value.toLocaleString(locale, { maximumFractionDigits: 1 });
  if (seconds < 60) return `${n(seconds)} s`;
  if (seconds < 3600) return `${n(seconds / 60)} min`;
  if (seconds < 86400) return `${n(seconds / 3600)} h`;
  return `${n(seconds / 86400)} d`;
}

/** Ein Vorschlag für den Anfang, je Baustein. */
export function startSpec(type: InsightType, kinds: KindInfo[]): Spec {
  const first = kinds[0]?.kind ?? '';
  switch (type) {
    case 'funnel':
      return { type, days: 30, window_days: 30, steps: [{ kind: first }, { kind: kinds[1]?.kind ?? first }] };
    case 'duration':
      return { type, days: 30, from: { kind: first }, to: { kind: kinds[1]?.kind ?? first } };
    case 'frequency':
      return { type, days: 30, kinds: first ? [first] : [], case: 'subject' };
    case 'rows':
      return { type, days: 30, kinds: first ? [first] : [], filters: [], limit: 100 };
    default:
      return { type: 'timeseries', days: 30, kinds: first ? [first] : [], interval: 'day', metric: 'count', filters: [] };
  }
}
