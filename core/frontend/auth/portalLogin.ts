import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Anmelden im Portal in zwei Schritten (Kunden-Portal 0.5, `accounts/portal_login.py`): erst die
 * E-Mail-Adresse (`/api/auth/portal/start`), dann Passwort (`/portal/password`) oder Code per Mail
 * (`/portal/code`) - oder der Hinweis, ein Passwort über „Passwort vergessen“ festzulegen.
 *
 * Die Logik ohne Oberfläche - geprüft in `portalLogin.test.ts`.
 */

export type PortalStep = 'password' | 'code' | 'set_password';

export interface StartAnswer {
  step: PortalStep;
  /** Nur beim Code: so lange gilt er. */
  minutes?: number;
  /** Nur beim Code: frühestens dann geht ein neuer hinaus (Sekunden). */
  resend_after?: number;
}

/** Fehler einer Anfrage: der Text vom Server und der Status - 401 gehört ans Feld, alles andere in den Toast. */
export class PortalLoginError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

/** Die Seite meldet in zwei Schritten an: unter `?portal` oder der Portal-Adresse eines Unternehmens - nie unter `?team`. */
export function isPortalLogin(params: Pick<URLSearchParams, 'has'>, portalHost: boolean): boolean {
  if (params.has('team')) return false;
  return params.has('portal') || portalHost;
}

/** Wohin eine Seite ohne Anmeldung schickt: aus einem Portal in die Anmeldung des Portals. */
export function loginPath(pathname: string, portalPaths: string[]): string {
  const inPortal = portalPaths.some((home) => home && (pathname === home || pathname.startsWith(home + '/')));
  return inPortal ? '/login?portal' : '/login';
}

/** Nur Ziffern, höchstens sechs - so, wie man sie abtippt oder aus der Mail einfügt („123 456“). */
export function cleanCode(input: string): string {
  return input.replace(/\D/g, '').slice(0, 6);
}

export function isCompleteCode(code: string): boolean {
  return /^\d{6}$/.test(code);
}

/** Noch so viele Sekunden bis „Code erneut senden“ - nie unter null. */
export function secondsLeft(sentAt: number, after: number, now: number): number {
  return Math.max(0, Math.ceil((sentAt + after * 1000 - now) / 1000));
}

async function post<T>(url: string, body: unknown): Promise<T> {
  // Login-CSRF wie bei `/auth/login`: ohne Keks erst holen (`/auth/config` setzt ihn).
  if (!csrfToken()) await apiFetch('/api/auth/config');
  const response = await apiFetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify(body)
  });
  const data = await readJson<T>(response);
  if (!response.ok || data === null) throw new PortalLoginError(failureMessage(response, data), response.status);
  return data;
}

export function startPortalLogin(email: string): Promise<StartAnswer> {
  return post<StartAnswer>('/api/auth/portal/start', { email });
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function portalPassword(email: string, password: string): Promise<any> {
  return post('/api/auth/portal/password', { email, password });
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function portalCode(email: string, code: string): Promise<any> {
  return post('/api/auth/portal/code', { email, code });
}
