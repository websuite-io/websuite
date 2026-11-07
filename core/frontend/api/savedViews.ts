import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Gespeicherte Ansichten der Listen (Core 1.3.4) - `/api/views` (`platform/views_api.py`).
 *
 * Eine Ansicht ist die Adresse einer Datentabelle (Filter, Suche, Sortierung) und ihre
 * ausgeblendeten Spalten, unter einem Namen. Persönliche legt jedes Konto an, die für alle nur
 * ein Admin. Was eine Ansicht zeigt, entscheidet `/api/db` mit den Rechten dessen, der sie öffnet.
 */

export interface SavedViewSpec {
  list: string;
  name: string;
  /** Die Adresse ohne `?` - wie `toSearchParams` sie baut, ohne Seite. */
  query: string;
  hidden: string[];
}

export interface SavedView extends SavedViewSpec {
  id: string;
  shared: boolean;
  can_edit: boolean;
}

/** Der Schlüssel einer Liste - wie `LIST_KEY` am Server; andere Listen haben keine Ansichten. */
export const LIST_KEY = /^[A-Za-z0-9_.:-]{1,120}$/;

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || body === null) throw new Error(failureMessage(response, body));
  return body;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export async function loadViews(list: string): Promise<SavedView[]> {
  return (await parsed<{ views: SavedView[] }>(await apiFetch(`/api/views?list=${encodeURIComponent(list)}`))).views;
}

/** Alle Ansichten für alle - für das Anpassungspaket (nur Admins). */
export async function loadSharedViews(): Promise<SavedView[]> {
  return (await parsed<{ views: SavedView[] }>(await apiFetch('/api/views/shared'))).views;
}

export async function createView(spec: SavedViewSpec & { shared: boolean }): Promise<SavedView> {
  return parsed<SavedView>(await apiFetch('/api/views', json('POST', spec)));
}

export async function updateView(id: string, patch: Partial<Pick<SavedViewSpec, 'name' | 'query' | 'hidden'>>): Promise<SavedView> {
  return parsed<SavedView>(await apiFetch(`/api/views/${encodeURIComponent(id)}`, json('PATCH', patch)));
}

export async function deleteView(id: string): Promise<void> {
  await parsed(await apiFetch(`/api/views/${encodeURIComponent(id)}`, json('DELETE')));
}

/** Die Adresse einer Ansicht ohne Seite und in fester Reihenfolge - so lässt sie sich vergleichen. */
export function viewQuery(params: Pick<URLSearchParams, 'entries'>): string {
  const entries = [...params.entries()].filter(([key]) => key !== 'seite');
  entries.sort(([a, x], [b, y]) => (a === b ? x.localeCompare(y) : a.localeCompare(b)));
  return new URLSearchParams(entries).toString();
}

/** Ist die Ansicht gerade offen? Gleiche Adresse und gleiche ausgeblendete Spalten. */
export function isActive(view: SavedViewSpec, query: string, hidden: Iterable<string>): boolean {
  const mine = [...new Set(hidden)].sort();
  const theirs = [...new Set(view.hidden)].sort();
  return view.query === query && mine.length === theirs.length && mine.every((c, i) => c === theirs[i]);
}
