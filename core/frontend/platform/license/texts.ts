/**
 * Die Volltexte, so wie sie im Repository liegen.
 *
 * Der Server liest sie aus den Dateien im Repository (`LICENSE`, `COPYRIGHT.md`
 * und die in `licenses/`) - dieselben, die mit dem Code
 * weitergegeben werden, keine Kopie. Geladen wird erst, wenn jemand den Dialog
 * öffnet. Gegenstück: `TEXTS` in `core/backend/platform/license.py`.
 */
import { apiFetch, failureMessage } from '#core/api/http.ts';
import type { LicenseText } from './summary';

export async function loadLicenseText(which: LicenseText): Promise<string> {
  const response = await apiFetch(`/api/license/text/${which}`);
  if (!response.ok) throw new Error(failureMessage(response, null));
  return response.text();
}
