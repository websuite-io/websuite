import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Gruppen und Konten - Einstellungen → Gruppen (`accounts/groups_api.py`).
 * Nur für Administratoren.
 */

export interface GroupInfo {
  name: string;
  members: number;
  /** Rechte dieser Gruppe (`registry/rights.py`). */
  rights: string[];
}

/** Ein Recht, das ein Modul angemeldet hat - Beschriftung `<modul>.rights.<rest>`. */
export interface RightInfo {
  name: string;
  module: string;
}

export const rightLabel = (name: string) => {
  const [module, ...rest] = name.split('.');
  return `${module}.rights.${rest.join('.')}`;
};

export interface AccountInfo {
  id: string;
  username: string;
  email: string;
  is_staff: boolean;
  groups: string[];
  /** Gruppen kommen bei jeder Anmeldung aus Libre Workspace - hier nur ansehen. */
  oidc: boolean;
  /** Rechte direkt an diesem Konto - dazu kommen die seiner Gruppen. */
  rights: string[];
  /** Dienstkonto (Core 1.3.8): wofür es da ist - sonst `null`. Nur mit API-Schlüssel, nie im Browser. */
  service?: string | null;
}

/** Ein Schlüssel eines Dienstkontos - das Geheimnis steht nur einmal in der Antwort beim Anlegen. */
export interface ServiceKey {
  id: string;
  name: string;
  scope: 'read' | 'write';
  prefix: string;
  created_at: string;
  last_used_at: string | null;
  secret?: string;
}

export interface GroupsOverview {
  groups: GroupInfo[];
  accounts: AccountInfo[];
  rights: RightInfo[];
}

async function overview(response: Response): Promise<GroupsOverview> {
  const parsed = await readJson<GroupsOverview>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
  body: body === undefined ? undefined : JSON.stringify(body)
});

export const loadGroups = async () => overview(await apiFetch('/api/groups'));
export const createGroup = async (name: string) => overview(await apiFetch('/api/groups', json('POST', { name })));
export const deleteGroup = async (name: string) =>
  overview(await apiFetch(`/api/groups/${encodeURIComponent(name)}`, json('DELETE')));
export const setAccountGroups = async (id: string, groups: string[]) =>
  overview(await apiFetch(`/api/groups/accounts/${encodeURIComponent(id)}`, json('PUT', { groups })));
export const setGroupRights = async (name: string, rights: string[]) =>
  overview(await apiFetch(`/api/groups/${encodeURIComponent(name)}/rights`, json('PUT', { rights })));
export const setAccountRights = async (id: string, rights: string[]) =>
  overview(await apiFetch(`/api/groups/accounts/${encodeURIComponent(id)}/rights`, json('PUT', { rights })));

export const createServiceAccount = async (label: string) =>
  overview(await apiFetch('/api/groups/service-accounts', json('POST', { label })));
export const removeServiceAccount = async (id: string) =>
  overview(await apiFetch(`/api/groups/service-accounts/${encodeURIComponent(id)}`, json('DELETE')));

async function parsed<T>(response: Response): Promise<T> {
  const body = await readJson<T>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export const loadServiceKeys = async (id: string) =>
  parsed<ServiceKey[]>(await apiFetch(`/api/groups/service-accounts/${encodeURIComponent(id)}/keys`));
export const createServiceKey = async (id: string, name: string, scope: 'read' | 'write') =>
  parsed<ServiceKey>(await apiFetch(`/api/groups/service-accounts/${encodeURIComponent(id)}/keys`, json('POST', { name, scope })));
export const revokeServiceKey = async (id: string, keyId: string) =>
  parsed<{ revoked: boolean }>(
    await apiFetch(`/api/groups/service-accounts/${encodeURIComponent(id)}/keys/${encodeURIComponent(keyId)}`, json('DELETE'))
  );
