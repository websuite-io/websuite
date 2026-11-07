/**
 * Die Lizenz dieser Installation - bestätigt oder nicht.
 * Gegenstück: `core/backend/platform/license.py`.
 */

import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';

export interface LicenseStatus {
  /** Die Fassung, die gerade gilt. */
  version: string;
  /** Hat ein Administrator genau diese Fassung bestätigt? */
  accepted: boolean;
  accepted_by: string | null;
  accepted_at: string | null;
  /** Die Fassung, die zuletzt bestätigt wurde - auch eine ältere. */
  accepted_version: string | null;
  /** `beta`, `alpha` oder leer (Release) - aus `MODULSTACK_CHANNEL`. */
  channel?: string;
}

async function parse(response: Response): Promise<LicenseStatus> {
  const parsed = await readJson<LicenseStatus>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}

export async function loadLicense(): Promise<LicenseStatus> {
  return parse(await apiFetch('/api/license'));
}

export async function acceptLicense(): Promise<LicenseStatus> {
  return parse(
    await apiFetch('/api/license/accept', {
      method: 'POST',
      headers: { 'X-CSRFToken': csrfToken() }
    })
  );
}
