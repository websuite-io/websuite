import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** Wazuh - Gegenstück: `backend/api.py` dieser Erweiterung. Nur lesend. */
export interface WazuhSettings {
  api: string;
  indexer: string;
  agent: string;
  min_level: number;
  notify_level: number;
}

export interface WazuhAgent {
  id: string;
  name: string;
  status: 'active' | 'disconnected' | 'never_connected' | 'pending' | string;
  version: string;
  last_keep_alive: string;
  os: string;
  ip: string;
}

export interface WazuhAlert {
  id: string;
  time: string;
  level: number;
  rule: string;
  description: string;
  groups: string[];
  agent: string;
  path: string;
  event: string;
}

export interface WazuhFile {
  file: string;
  date: string;
  changes: number | null;
  type: string;
  user: string;
}

export interface WazuhOverview {
  configured: boolean;
  settings: WazuhSettings;
  agent: WazuhAgent | null;
  agent_error: string;
  fim: { last_scan: { start: string; end: string } | null; files: WazuhFile[] } | null;
  alerts: { total: number; alerts: WazuhAlert[] } | null;
  alerts_error: string;
  fim_events: { total: number; alerts: WazuhAlert[] } | null;
}

const BASE = '/api/libreworkspace/wazuh';

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await apiFetch(`${BASE}${path}`, init);
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadWazuhSettings = () => json<WazuhSettings>('');
export const saveWazuhSettings = (body: Partial<WazuhSettings>) =>
  json<WazuhSettings>('', { method: 'PUT', headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() }, body: JSON.stringify(body) });
export const loadWazuhOverview = () => json<WazuhOverview>('/overview');

/**
 * Stufen von Wazuh (0-15) in drei Farben: ab 12 hoch (rot), ab 7 mittel (gelb), darunter niedrig.
 * Farben nur über Tokens.
 */
export function levelTone(level: number): 'high' | 'medium' | 'low' {
  if (level >= 12) return 'high';
  if (level >= 7) return 'medium';
  return 'low';
}

export const LEVEL_CLASS: Record<'high' | 'medium' | 'low', string> = {
  high: 'bg-destructive/15 text-destructive',
  medium: 'bg-warning/15 text-warning',
  low: 'bg-muted text-muted-foreground'
};

/** Punkt für den Agenten: aktiv grün, getrennt rot, sonst grau. */
export function agentDot(status: string | undefined): string {
  if (status === 'active') return 'bg-success';
  if (status === 'disconnected') return 'bg-destructive';
  return 'bg-muted-foreground/40';
}

/** Zeit aus Wazuh (`2026-10-30T10:05:00.000+0000`) als Datum - ungültig bleibt `null`. */
export function wazuhDate(value: string): Date | null {
  if (!value) return null;
  const normal = value.replace(/([+-]\d{2})(\d{2})$/, '$1:$2');
  const date = new Date(normal);
  return Number.isNaN(date.getTime()) ? null : date;
}
