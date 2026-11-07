/**
 * Was der angemeldete Zugang im Portal darf (Kunden-Portal 0.5) - einmal von `/api/portal/me` geholt
 * (`PortalLayout`), für alle Seiten. Nur fürs Ausblenden: geprüft wird an jedem Endpunkt am Server.
 */
import type { PortalMe } from '../types';
import { loadMe } from './api';

export const portal = $state<{ me: PortalMe | null }>({ me: null });

export async function refreshPortalMe(): Promise<PortalMe | null> {
  portal.me = await loadMe().catch(() => null);
  return portal.me;
}

/** Darf der Zugang schreiben (Anliegen, Antworten, Anhänge)? Solange es niemand weiß: nein. */
export function canWrite(): boolean {
  return portal.me?.access?.read_only === false;
}

/** Darf der Zugang Zugänge verwalten (Seite „Zugänge“)? */
export function canManage(): boolean {
  return portal.me?.access?.manage_accounts === true;
}
