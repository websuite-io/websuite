/** Die Endpunkte der Erweiterung - `/api/crm/nextcloud` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/** `none`: kein Pfad; `folder`: vorhanden; `missing`: fehlt in Nextcloud; `file`: dort liegt eine Datei. */
export type FolderStatus = 'none' | 'no_connection' | 'folder' | 'missing' | 'file' | 'error';

export interface OrganizationFolder {
  path: string;
  connection_id: string;
  status: FolderStatus;
  /** Die Meldung bei `error`. */
  detail: string;
  /** Wo der Ordner in Nextcloud aufgeht - leer ohne Verbindung. */
  url: string;
  /** Die Verbindungen der Art `nextcloud` zum Wählen. */
  connections: { id: string; label: string }[];
}

async function call<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await apiFetch(`/api/crm/nextcloud${path}`, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: method === 'GET' ? undefined : JSON.stringify(body ?? {})
  });
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const base = (organizationId: string) => `/organizations/${encodeURIComponent(organizationId)}/folder`;

export const loadFolder = (organizationId: string) => call<OrganizationFolder>(base(organizationId));
export const saveFolder = (organizationId: string, values: { path: string; connection_id: string }) =>
  call<OrganizationFolder>(base(organizationId), 'PUT', values);
export const createFolder = (organizationId: string) => call<OrganizationFolder>(`${base(organizationId)}/create`, 'POST');

/** Einstellungen der Erweiterung (nur Administratoren): der Wurzelordner, leer = keine Einschränkung. */
export interface FolderSettings {
  root: string;
}

export const loadFolderSettings = () => call<FolderSettings>('/settings');
export const saveFolderSettings = (values: FolderSettings) => call<FolderSettings>('/settings', 'PUT', values);
