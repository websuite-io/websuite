import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Kennzahl, Verlauf und Aktivität aus dem Ereignisspeicher - Gegenstück:
 * `modules/dashboard/extensions/zahlen/backend/api.py`. Echte Werte: was es nicht gibt, ist 0 oder
 * leer, nie erfunden.
 */

/** Eine Art, die sich zählen lässt - `label` ist ein Schlüssel für `t()` (das Modul meldet ihn). */
export interface Kind {
  name: string;
  label: string;
  module: string;
}

export interface Series {
  kind: string;
  label: string;
  days: number;
  /** Die Tage des Zeitraums, heute zuletzt (`YYYY-MM-DD`). */
  dates: string[];
  values: number[];
  /** Derselbe Tag im Zeitraum davor - für den Vergleich. */
  previous: number[];
  total: number;
  previous_total: number;
  truncated: boolean;
}

export interface ActivityItem {
  at: string;
  kind: string;
  label: string;
  module: string;
  title: string;
}

/** Zeiträume, die der Server rechnet (Tage). */
export const KPI_DAYS = ['7', '30'] as const;
export const CHART_DAYS = ['14', '30', '90'] as const;
export const CHART_FORMS = ['area', 'line', 'bar'] as const;
export type ChartForm = (typeof CHART_FORMS)[number];

/** Ein Fehler mit dem Status des Servers - 404 heißt: diese Zahl gibt es (hier) nicht. */
export class ZahlenError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

async function get<T>(path: string): Promise<T> {
  const response = await apiFetch(`/api/dashboard/zahlen/${path}`);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new ZahlenError(failureMessage(response, parsed), response.status);
  return parsed;
}

export const loadKinds = () => get<{ kinds: Kind[] }>('kinds').then((body) => body.kinds);

export function loadSeries(kind: string, days: number | string): Promise<Series> {
  const query = new URLSearchParams({ kind, days: String(days) });
  return get<Series>(`series?${query}`);
}

export const loadActivity = (limit = 20) => get<{ items: ActivityItem[] }>(`activity?limit=${limit}`).then((b) => b.items);

/** Ein Zeitraum aus den Einstellungen - nur, was angeboten wird, sonst die Vorgabe. */
export function daysOf(value: unknown, allowed: readonly string[], fallback: string): number {
  const text = String(value ?? '');
  return Number(allowed.includes(text) ? text : fallback);
}

/** Veränderung zum Zeitraum davor als Anteil (0.25 = +25 %); ohne Vergleichswert `null`, nie unendlich. */
export function change(total: number, previous: number): number | null {
  if (!previous) return null;
  return (total - previous) / previous;
}

/** Die Punkte für ein Diagramm: je Tag Wert und Vortageszeitraum, mit kurzem Datum. */
export function points(series: Series, locale: string) {
  const format = new Intl.DateTimeFormat(locale, { day: '2-digit', month: '2-digit' });
  return series.dates.map((iso, i) => {
    const [y, m, d] = iso.split('-').map(Number);
    return { day: i + 1, label: format.format(new Date(y, m - 1, d)), value: series.values[i] ?? 0, previous: series.previous[i] ?? 0 };
  });
}

/** Höchstens `max` Beschriftungen auf der Zeitachse - sonst stoßen sie am Handy aneinander. */
export function axisTicks(labels: string[], max = 5): string[] {
  const every = Math.max(1, Math.ceil(labels.length / max));
  // Nicht ganz am Rand: dort stieße die erste an die Beschriftung der y-Achse.
  return labels.filter((_, i) => i % every === Math.floor(every / 2));
}

/** „vor 5 Minuten“, „gestern“ … in der Sprache der Oberfläche. */
export function relativeTime(iso: string, now: Date, locale: string): string {
  const seconds = Math.round((new Date(iso).getTime() - now.getTime()) / 1000);
  const format = new Intl.RelativeTimeFormat(locale, { numeric: 'auto' });
  const abs = Math.abs(seconds);
  if (abs < 60) return format.format(0, 'second');
  if (abs < 3600) return format.format(Math.round(seconds / 60), 'minute');
  if (abs < 86400) return format.format(Math.round(seconds / 3600), 'hour');
  return format.format(Math.round(seconds / 86400), 'day');
}

/** Welcher Zustand ein Fehler ist: 404 → die Zahl fehlt (Modul aus, kein Recht), sonst ein Fehler. */
export function failureKind(error: unknown): 'setup' | 'error' {
  return error instanceof ZahlenError && error.status === 404 ? 'setup' : 'error';
}
