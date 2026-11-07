import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';
import type { Locale, TermOverrides } from '#core/i18n/translate.ts';

/**
 * Begriffe überschreiben (Core 1.3.4) - `/api/i18n/overrides` (`platform/terms_api.py`).
 *
 * Lesen ohne Anmeldung (die Anmeldeseite zeigt Texte), schreiben nur Admins mit Sitzung. Ein
 * Eintrag `null` oder leer nimmt den eigenen Text zurück - dann gilt wieder der Katalog.
 */

export type TermChanges = Partial<Record<Locale, Record<string, string | null>>>;

async function parsed(response: Response): Promise<TermOverrides> {
  const body = await readJson<TermOverrides>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export const loadTermOverrides = async () => parsed(await apiFetch('/api/i18n/overrides'));

export async function saveTermOverrides(changes: TermChanges): Promise<TermOverrides> {
  return parsed(
    await apiFetch('/api/i18n/overrides', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(changes)
    })
  );
}
