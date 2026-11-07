import { apiFetch, failureMessage, readJson } from './http';

/** Suche über alle Module (Core 1.3.8) - `/api/search` (`platform/search.py`). */
export interface SearchHit {
  title: string;
  /** Schlüssel für `t()` aus den Texten des Moduls - was für ein Treffer. */
  kind: string;
  detail: string;
  /** Die volle Nummer des Treffers (`O3305PR1T1`), wenn er eine hat - angezeigt kurz mit `RecordNumber`. */
  number?: string;
  /** Pfad der App. */
  href: string;
}

export interface SearchGroup {
  module: string;
  hits: SearchHit[];
}

export const MIN_QUERY = 2;

export async function searchAll(text: string, signal?: AbortSignal): Promise<SearchGroup[]> {
  const response = await apiFetch(`/api/search?q=${encodeURIComponent(text)}`, { signal });
  const parsed = await readJson<{ groups: SearchGroup[] }>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed.groups;
}
