import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Weitergabe der Protokolle an einen anderen Server (Server 0.1.5, Stufe 4) - Gegenstück:
 * `backend/weitergabe.py`. Eingerichtet wird sie nur auf dem Server (`websuite-host protokoll
 * --weiterleiten`); hier wird gelesen und nur die Schwelle für den Alarm eingestellt.
 */
export type ForwardingState = 'off' | 'unknown' | 'ok' | 'stuck';
export type ForwardingReason = 'inactive' | 'stale' | 'no_progress' | 'dropped';

export interface ForwardingData {
  configured: boolean;
  target?: string;
  peer?: string;
  interval?: number;
  active?: boolean | null;
  stats_available?: boolean;
  disk_bytes?: number | null;
  max_disk_bytes?: number | null;
  stats_at?: string | null;
  window_start?: string | null;
  last_success?: string | null;
  queue?: number | null;
  processed?: number | null;
  suspended?: boolean | null;
  discarded?: number | null;
  dropped_recently?: boolean;
}

export interface Forwarding {
  forwarding: ForwardingData | null;
  error: string;
  evaluation: { state: ForwardingState; reasons: ForwardingReason[]; waiting: boolean; since: string | null };
  settings: { stuck_minutes: number };
}

const BASE = '/api/libreworkspace/protokoll/weitergabe';

async function json<T>(init?: RequestInit): Promise<T> {
  const response = await apiFetch(BASE, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadForwarding = () => json<Forwarding>();
export const saveForwardingSettings = (stuckMinutes: number) =>
  json<{ stuck_minutes: number }>({
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ stuck_minutes: stuckMinutes })
  });

/** Punkt je Zustand - Farben nur über Tokens. */
export const STATE_DOT: Record<ForwardingState, string> = {
  ok: 'bg-success',
  stuck: 'bg-destructive',
  unknown: 'bg-muted-foreground/40',
  off: 'bg-muted-foreground/40'
};

/** 1,5 MB - für den Puffer auf der Platte. */
export function formatSize(bytes: number | null | undefined, locale: string): string {
  if (bytes == null) return '–';
  const units = ['B', 'KB', 'MB', 'GB', 'TB'];
  let n = bytes;
  let i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i++;
  }
  return `${n.toLocaleString(locale, { maximumFractionDigits: n < 10 && i > 0 ? 1 : 0 })} ${units[i]}`;
}

/** „vor 3 Min.“ - wann zuletzt etwas hinüberging. */
export function ago(iso: string | null | undefined, now: number, locale: string): string {
  if (!iso) return '–';
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: 'auto', style: 'short' });
  const abs = Math.abs(seconds);
  if (abs < 90) return rtf.format(seconds, 'second');
  if (abs < 90 * 60) return rtf.format(Math.round(seconds / 60), 'minute');
  if (abs < 36 * 3600) return rtf.format(Math.round(seconds / 3600), 'hour');
  return rtf.format(Math.round(seconds / 86400), 'day');
}

/** Anteil des Puffers in Prozent (0-100) oder `null`, wenn die Grenze unbekannt ist. */
export function bufferPercent(data: ForwardingData | null): number | null {
  if (!data?.max_disk_bytes || data.disk_bytes == null) return null;
  return Math.min(100, Math.round((data.disk_bytes / data.max_disk_bytes) * 100));
}
