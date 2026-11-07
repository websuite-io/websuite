import { csrfToken } from './csrf';
import { apiFetch, failureMessage, readJson } from './http';
import type { DesignTheme } from '#core/design/designTokens.ts';

/**
 * Eigene Logos dieser Installation (`platform/brand_api.py`). Lesen ohne Anmeldung,
 * ändern nur Admins. `null` heisst: es gilt das Logo des Produkts.
 */
export type BrandSlot =
  | 'logo_light'
  | 'logo_dark'
  | 'icon'
  | 'login_background'
  | 'login_background_dark'
  | 'dashboard_background'
  | 'dashboard_background_dark';
export interface BrandOptions {
  /** Das Dashboard-Bild hinter jeder App. */
  background_everywhere: boolean;
  /** Karten und Tabellen leicht durchsichtig, mit Milchglas. */
  translucent: boolean;
}
/**
 * Das Aussehen des Portals eines Unternehmens (Core 1.3.5, Stufe 4): Name, Farbe (Token oder `#rrggbb`)
 * und Logo - für ein Portal-Konto das seines Zugangs, ohne Anmeldung das der Portal-Adresse. `null`
 * bei nur einem Unternehmen und für das Team.
 */
export interface PortalLook {
  name: string;
  color: string;
  logo: string | null;
}
/** `theme`: das Design für alle (Vorgabe eines Admins); ein eigenes je Konto geht vor. */
export type BrandOverrides = Record<BrandSlot, string | null> & { options: BrandOptions; theme: DesignTheme | null; portal?: PortalLook | null };

async function parsed(response: Response): Promise<BrandOverrides> {
  const body = await readJson<BrandOverrides>(response);
  if (!response.ok || !body) throw new Error(failureMessage(response, body));
  return body;
}

export const loadBrandOverrides = async () => parsed(await apiFetch('/api/brand'));

export async function uploadBrand(slot: BrandSlot, file: File): Promise<BrandOverrides> {
  const form = new FormData();
  form.append('file', file);
  return parsed(await apiFetch(`/api/brand/${slot}`, { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form }));
}

export const resetBrand = async (slot: BrandSlot) =>
  parsed(await apiFetch(`/api/brand/${slot}`, { method: 'DELETE', headers: { 'X-CSRFToken': csrfToken() } }));

export async function saveBrandOptions(options: Partial<BrandOptions>): Promise<BrandOverrides> {
  return parsed(
    await apiFetch('/api/brand/options', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(options)
    })
  );
}

/** Ein Design als Vorgabe für alle - `null` entfernt sie. */
export async function saveTeamTheme(theme: DesignTheme | null): Promise<BrandOverrides> {
  return parsed(
    await apiFetch('/api/brand/theme', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify({ theme })
    })
  );
}

