/** Das eigene Profilbild (`/api/auth/avatar`, `core/backend/accounts/avatar_api.py`). */
import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

async function avatarOf(response: Response): Promise<string | null> {
  const data = await readJson<{ avatar: string | null }>(response);
  if (!response.ok || data === null) throw new Error(failureMessage(response, data));
  return data.avatar;
}

/** Hochladen - gibt die neue Adresse des Bilds zurück. */
export async function uploadAvatar(file: File): Promise<string | null> {
  const form = new FormData();
  form.append('file', file);
  return avatarOf(await apiFetch('/api/auth/avatar', { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form }));
}

export async function removeAvatar(): Promise<null> {
  await avatarOf(await apiFetch('/api/auth/avatar', { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));
  return null;
}
