import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Was „Skript üben“ über `/api/db` hinaus anbietet - `/api/scripts/…` (1.0, `backend/api.py`).
 */

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const post = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: JSON.stringify(body)
});

export interface ScriptOverview {
  /** Je Abschnitt `[getippt, gesprochen]`. */
  scores: [number, number][];
  due: number;
  /** Nur bei eigenen Skripten: die Gruppen, mit denen es geteilt ist. */
  shared?: string[];
}

/** Lernstand je Skript für die Liste - eine Anfrage für alle. */
export const loadOverview = async () =>
  (await json<{ scripts: Record<string, ScriptOverview> }>(await apiFetch('/api/scripts/overview'))).scripts;

export interface TeamMember {
  username: string;
  name: string;
  sections: number;
  started: number;
  mastered: number;
  percent: number;
  due: number;
  last_practiced: string | null;
  runs: number;
}

export interface TeamScript {
  id: string;
  title: string;
  owner: string;
  groups: string[];
  members: TeamMember[];
}

/** Lernstand des Teams - nur mit dem Recht `scripts.team`. */
export const loadTeam = async () =>
  (await json<{ scripts: TeamScript[] }>(await apiFetch('/api/scripts/team'))).scripts;

export interface StorageOverview {
  scripts: { script_id: string | null; title: string; count: number; bytes: number }[];
  bytes: number;
  count: number;
  keep_days: number;
}

export const loadStorage = async () => json<StorageOverview>(await apiFetch('/api/scripts/storage'));

export const cleanupRecordings = async (days: number, scriptId?: string | null) =>
  json<{ deleted: number; bytes: number }>(
    await apiFetch('/api/scripts/storage/cleanup', post({ days, script_id: scriptId ?? null }))
  );
