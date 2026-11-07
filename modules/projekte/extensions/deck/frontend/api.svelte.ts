/**
 * Das Deck-Board eines Projekts - `/api/projekte/deck` (`backend/api.py`).
 *
 * `projectBoards` hält das Board je Projekt für alle Beiträge der Seite (Seitenleiste, Meilensteine, Aufgabe) -
 * eine Abfrage je Projekt; `saveBoard` schreibt es dort gleich hinein. Seit 0.2 auch die Karten der Aufgaben
 * (`cards`) - `ensureBoard(id, true)` holt sie neu, wenn eine Aufgabe aufgeht (ihre Karte entsteht erst beim
 * Speichern). Dazu der Schalter des Abgleichs (`loadSync`, `saveSync`, `syncNow`).
 */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface DeckBoard {
  id: number;
  title: string;
  connection_id: string;
  /** Wo das Board in Nextcloud aufgeht - leer ohne Verbindung. Gebaut am Server aus der Verbindung. */
  url: string;
}

export interface ProjectDeck {
  board: DeckBoard | null;
  /** Aufgabe → Adresse ihrer Karte (gebaut am Server) - nur mit Abgleich. */
  cards: Record<string, string>;
  /** Darf das Konto ein Board wählen (Administratoren)? */
  can_edit: boolean;
}

export interface BoardChoices {
  connections: { id: string; label: string }[];
  connection_id: string;
  boards: { id: number; title: string }[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/projekte/deck${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const projectBoards = $state<Record<string, ProjectDeck>>({});
const pending = new Map<string, Promise<void>>();

export function ensureBoard(projectId: string, fresh = false): Promise<void> {
  if (projectBoards[projectId] && !fresh) return Promise.resolve();
  const running = pending.get(projectId);
  if (running) return running;
  const load = call<ProjectDeck>(`/projects/${encodeURIComponent(projectId)}`)
    .then((found) => {
      projectBoards[projectId] = found;
    })
    .catch(() => {
      projectBoards[projectId] ??= { board: null, cards: {}, can_edit: false };
    })
    .finally(() => pending.delete(projectId));
  pending.set(projectId, load);
  return load;
}

export const loadBoards = (connectionId = '') =>
  call<BoardChoices>(`/boards${connectionId ? `?connection_id=${encodeURIComponent(connectionId)}` : ''}`);

export async function saveBoard(projectId: string, values: { connection_id: string; board_id: number | null }): Promise<ProjectDeck> {
  const saved = await call<ProjectDeck>(`/projects/${encodeURIComponent(projectId)}`, 'PUT', values);
  projectBoards[projectId] = saved;
  return saved;
}

export interface SyncState {
  enabled: boolean;
  last_sync_at: string | null;
  /** Ein Satz ohne Interna - leer, wenn der letzte Lauf geklappt hat. */
  last_error: string;
  report: Record<string, number | boolean>;
  waiting: number;
  boards: number;
  run?: { state?: string; result?: string; error?: string };
}

export const loadSync = () => call<SyncState>('/settings');
export const saveSync = (enabled: boolean) => call<SyncState>('/settings', 'PUT', { enabled });
export const syncNow = () => call<SyncState>('/settings/sync', 'POST');
