import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

/**
 * Eigener Name und eigenes Symbol je App (`platform/looks_api.py`, Einstellungen → Module und Apps).
 * Leere Felder heissen: es gilt der mitgelieferte Wert.
 */
export interface AppLook {
  label: string;
  /** Ein Name aus `ICON_NAMES`. */
  icon: string;
  /** Adresse des eigenen Logos, sonst leer. */
  image: string;
}
export type AppLooks = Record<string, AppLook>;

async function parsed(response: Response): Promise<AppLooks> {
  const body = await readJson<{ looks: AppLooks }>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body.looks;
}

export const loadLooks = async () => parsed(await apiFetch('/api/looks'));

export async function saveLook(id: string, look: Partial<Pick<AppLook, 'label' | 'icon'>>): Promise<AppLooks> {
  return parsed(
    await apiFetch(`/api/looks/${id}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(look)
    })
  );
}

export async function uploadLookImage(id: string, file: File): Promise<AppLooks> {
  const form = new FormData();
  form.append('file', file);
  return parsed(await apiFetch(`/api/looks/${id}/image`, { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form }));
}

export const resetLook = async (id: string) =>
  parsed(await apiFetch(`/api/looks/${id}`, { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));
