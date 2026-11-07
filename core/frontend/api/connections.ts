import { safeWebUrl } from '#core/design/safeHref.ts';
import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Verbindungen zu anderen Diensten - Einstellungen → Verbindungen
 * (`platform/connections_api.py`). Lesen darf jedes Konto, schreiben nur ein
 * Administrator. Das Geheimnis kommt nie zurück, nur `has_secret`.
 */

export interface ConnectionField {
  /** `url` und `secret` sind Spalten der Verbindung, alles andere steht in `options`. */
  name: string;
  /** Schlüssel für `t()`. */
  label: string;
  type: 'url' | 'secret' | 'text' | 'select' | 'toggle';
  /** Bei `select`: die Möglichkeiten (`label` ist ein Schlüssel für `t()`). */
  choices?: { value: string; label: string }[];
  /** Eine Erklärung im Tooltip neben dem Namen (Schlüssel für `t()`). */
  hint?: string;
  /** Das Feld gilt nur, wenn ein anderes Feld einen dieser Werte hat - etwa `{ auth: ['basic'] }`. */
  when?: Record<string, string[]>;
  /**
   * Wo das Feld in der App hinter der Adresse entsteht - etwa `/settings/api` für den
   * API-Schlüssel von n8n. Der Dialog zeigt daneben einen Link mit `label` (Schlüssel für `t()`).
   */
  open?: { path: string; label: string };
}

/** Gilt das Feld bei diesen Werten (`field.when`)? Eine Auswahl ohne Wert gilt mit ihrer ersten Möglichkeit. */
export function fieldApplies(field: ConnectionField, fields: ConnectionField[], value: (name: string) => unknown): boolean {
  if (!field.when) return true;
  return Object.entries(field.when).every(([name, allowed]) => {
    const other = fields.find((f) => f.name === name);
    const current = value(name) || other?.choices?.[0]?.value || '';
    return allowed.includes(String(current));
  });
}

/**
 * Die Stelle in der App: `path` an die eingetragene Adresse gehängt, mit deren Pfad
 * (`https://server/n8n` + `/settings/api`). Nur Webadressen - sonst `undefined`.
 */
export function openTarget(base: string, path: string): string | undefined {
  const root = safeWebUrl(base.trim());
  if (!root) return undefined;
  try {
    const url = new URL(root);
    return safeWebUrl(url.origin + url.pathname.replace(/\/+$/, '') + path);
  } catch {
    return undefined;
  }
}

export interface ConnectionKind {
  kind: string;
  /** Schlüssel für `t()`. */
  label: string;
  module: string;
  fields: ConnectionField[];
}

export interface Connection {
  id: string;
  kind: string;
  label: string;
  url: string;
  options: Record<string, unknown>;
  has_secret: boolean;
  /** Ist das Modul, das die Art anmeldet, gerade an? */
  available: boolean;
  /** Wer sie nutzt - Schlüssel für `t()`. */
  in_use: string[];
  last_test_ok: boolean | null;
  last_test_at: string | null;
  last_test_detail: string;
  updated_at: string;
}

export interface ConnectionsOverview {
  kinds: ConnectionKind[];
  connections: Connection[];
  /** Nur beim Anlegen: die neue Verbindung. */
  id?: string;
}

export interface ConnectionDraft {
  kind: string;
  label: string;
  url: string;
  /** Leer lässt ein vorhandenes Geheimnis, wie es ist. */
  secret: string;
  options: Record<string, unknown>;
}

export interface TestResult {
  ok: boolean;
  detail: string;
  extra: Record<string, unknown>;
}

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export const loadConnections = async () => parsed<ConnectionsOverview>(await apiFetch('/api/connections'));
export const createConnection = async (draft: ConnectionDraft) =>
  parsed<ConnectionsOverview>(await apiFetch('/api/connections', json('POST', draft)));
export const updateConnection = async (id: string, draft: ConnectionDraft) =>
  parsed<ConnectionsOverview>(await apiFetch(`/api/connections/${encodeURIComponent(id)}`, json('PUT', draft)));
export const deleteConnection = async (id: string) =>
  parsed<ConnectionsOverview>(await apiFetch(`/api/connections/${encodeURIComponent(id)}`, json('DELETE')));
export const testConnection = async (id: string) =>
  parsed<TestResult>(await apiFetch(`/api/connections/${encodeURIComponent(id)}/test`, json('POST')));
