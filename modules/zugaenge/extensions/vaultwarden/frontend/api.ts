/** Die Endpunkte der Erweiterung - `/api/zugaenge/vaultwarden` (`backend/api.py`). */

import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

export interface VaultwardenSettings {
  connection_id: string;
  /** Adresse der gewählten Verbindung, ohne `/` am Ende - leer, solange keine gewählt ist. */
  url: string;
}

export interface FoundVaultwarden {
  label: string;
  url: string;
  connected: boolean;
}

async function json<T>(response: Response): Promise<T> {
  const parsed = await readJson<T>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export const loadVaultwardenSettings = async () => json<VaultwardenSettings>(await apiFetch('/api/zugaenge/vaultwarden/settings'));

export const saveVaultwardenSettings = async (connection_id: string) =>
  json<VaultwardenSettings>(
    await apiFetch('/api/zugaenge/vaultwarden/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ connection_id })
    })
  );

export const loadFoundVaultwarden = async () =>
  (await json<{ apps: FoundVaultwarden[] }>(await apiFetch('/api/zugaenge/vaultwarden/found'))).apps;

/** Die Seite der Sends im Web-Tresor von Vaultwarden (Bitwarden-Web-Vault). */
export const sendsUrl = (url: string) => `${url}/#/sends`;
