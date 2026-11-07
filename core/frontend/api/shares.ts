import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Teilen mit Gruppen (Core 1.3.8) - `/api/shares/<tabelle>/<id>` (`platform/shares_api.py`).
 *
 * Eine Tabelle, die ein Modul mit `sharable=True` anmeldet, trägt in `/api/db` zwei Spalten mehr:
 * `share_level` (was das Konto darf) und `owner_name`. Freigaben setzt nur der Besitzer.
 */

export type ShareLevel = 'read' | 'write';
/** Was das Konto an einer Zeile darf. */
export type AccessLevel = 'owner' | ShareLevel;

export interface ShareEntry {
  group: string;
  level: ShareLevel;
}

export interface ShareState {
  level: AccessLevel;
  owner: string;
  /** Nur für den Besitzer - ein Mitglied erfährt nicht, wer die Zeile noch sieht. */
  shares: ShareEntry[];
  /** Die Gruppen, für die der Besitzer freigeben kann. */
  groups: string[];
}

/** `share_level` einer Zeile aus `/api/db`; fehlt es, gehört die Zeile dem Konto. */
export const accessOf = (row: { share_level?: string | null }): AccessLevel =>
  row.share_level === 'read' || row.share_level === 'write' ? row.share_level : 'owner';

export const canEdit = (row: { share_level?: string | null }) => accessOf(row) !== 'read';
export const isOwner = (row: { share_level?: string | null }) => accessOf(row) === 'owner';

const path = (table: string, id: string) => `/api/shares/${encodeURIComponent(table)}/${encodeURIComponent(id)}`;

async function state(response: Response): Promise<ShareState> {
  const parsed = await readJson<ShareState>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadShares = async (table: string, id: string) => state(await apiFetch(path(table, id)));

export const saveShares = async (table: string, id: string, shares: ShareEntry[]) =>
  state(
    await apiFetch(path(table, id), {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ shares })
    })
  );
