/**
 * Erneut anmelden im Popup: die Seite `/bestaetigt` im Popup meldet das Ergebnis über diesen Kanal.
 *
 * Kein `window.opener.postMessage`: Django (und der Anmeldedienst) schicken
 * `Cross-Origin-Opener-Policy: same-origin`, der Browser trennt das Popup beim Wechsel zum
 * Anmeldedienst vom öffnenden Fenster - zurück auf dieser Herkunft ist `opener` leer. Ein
 * `BroadcastChannel` verbindet Fenster derselben Herkunft trotzdem. Die Kennung je Versuch sorgt
 * dafür, dass nur die eigene Antwort zählt; ob die Sitzung frisch ist, entscheidet der Server.
 */

import { appPath } from '#core/design/safeHref.ts';
export const REAUTH_CHANNEL = 'modulstack-reauth';

export interface ReauthResult {
  ok: boolean;
  error: string;
}

/** Die Nachricht aus dem Popup - oder `null`, wenn sie nicht zu diesem Versuch gehört. */
export function acceptReauthMessage(data: unknown, id: string): ReauthResult | null {
  if (!id || typeof data !== 'object' || data === null) return null;
  const message = data as Record<string, unknown>;
  if (message.type !== REAUTH_CHANNEL || message.id !== id) return null;
  return { ok: message.ok === true, error: typeof message.error === 'string' ? message.error : '' };
}

/** Wohin die Seite `/bestaetigt` ohne Popup zurückgeht - nur ein Pfad dieser App. */
export function safeReturnPath(value: string | null): string {
  return appPath(value) ?? '/';
}

/** Die Fehlercodes von `oidc.py` (`_fail_for`); alles andere gilt als Fehler des Dienstes. */
const ERRORS = ['konto', 'nachweis', 'abgelehnt', 'zeit', 'dienst'];

/** Der Textschlüssel zu einem Fehlercode. */
export function reauthErrorKey(code: string): string {
  return `auth.reauth.error.${ERRORS.includes(code) ? code : 'dienst'}`;
}
