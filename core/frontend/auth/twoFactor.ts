import { encode } from 'uqr';
import { csrfToken } from '#core/api/csrf.ts';
import { apiFetch, failureMessage, readJson } from '#core/api/http.ts';

/**
 * Der zweite Faktor (Core 1.3.8, `core/backend/accounts/two_factor.py`): Stand, Einrichten mit
 * QR-Code, Bestätigen, Wiederherstellungscodes, Abschalten - und der zweite Schritt der Anmeldung
 * (`/api/auth/2fa/verify`). Der QR-Code entsteht im Browser (`uqr`), kein Dienst von außen sieht
 * das Geheimnis.
 */

export interface TwoFactorStatus {
  enabled: boolean;
  required: boolean;
  available: boolean;
  setup_required: boolean;
  recovery_left: number;
  confirmed_at: string | null;
}

export interface TwoFactorSetup {
  secret: string;
  uri: string;
  issuer: string;
  account: string;
}

/** Fehler mit Status - 400/401 gehören ans Feld, `reauth_required` öffnet den Dialog. */
export class TwoFactorError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string = ''
  ) {
    super(message);
  }
}

async function call<T>(method: string, url: string, body?: unknown): Promise<T> {
  if (!csrfToken()) await apiFetch('/api/auth/config');
  const response = await apiFetch(url, {
    method,
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const data = await readJson<T & { code?: string }>(response);
  if (!response.ok || data === null) throw new TwoFactorError(failureMessage(response, data), response.status, data?.code ?? '');
  return data;
}

export const twoFactorStatus = () => call<TwoFactorStatus>('GET', '/api/auth/2fa');
export const beginTwoFactor = () => call<TwoFactorSetup>('POST', '/api/auth/2fa/setup', {});
export const confirmTwoFactor = (code: string) =>
  call<TwoFactorStatus & { recovery_codes: string[]; program_access: number }>('POST', '/api/auth/2fa/confirm', { code });
/** Schlüssel und OAuth-Tokens von vor dem Einrichten widerrufen - sie fragen nie nach dem Faktor. */
export const revokeProgramAccess = () => call<{ revoked: number }>('POST', '/api/auth/2fa/revoke-access', {});
export const renewRecoveryCodes = (code: string) =>
  call<TwoFactorStatus & { recovery_codes: string[] }>('POST', '/api/auth/2fa/recovery', { code });
export const disableTwoFactor = (code: string) => call<TwoFactorStatus>('DELETE', '/api/auth/2fa', { code });
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const verifyTwoFactor = (code: string) => call<any>('POST', '/api/auth/2fa/verify', { code });

/** Antwortet die Anmeldung mit „jetzt der zweite Faktor“ statt mit dem Konto? */
export function needsSecondFactor(answer: unknown): boolean {
  return Boolean(answer && typeof answer === 'object' && (answer as { two_factor?: unknown }).two_factor === true);
}

/** Was man eingibt: sechs Ziffern aus der App - oder ein Wiederherstellungscode (Buchstaben, Ziffern, Striche). */
export function cleanSecondFactor(input: string, recovery: boolean): string {
  if (recovery) return input.toLowerCase().replace(/[^a-z0-9-]/g, '').slice(0, 19);
  return input.replace(/\D/g, '').slice(0, 6);
}

export function isCompleteSecondFactor(code: string, recovery: boolean): boolean {
  return recovery ? code.replace(/-/g, '').length === 16 : /^\d{6}$/.test(code);
}

/** Das Geheimnis in Vierergruppen - zum Abtippen, wenn die Kamera nicht geht. */
export function groupSecret(secret: string): string {
  return secret.replace(/(.{4})/g, '$1 ').trim();
}

/**
 * Der QR-Code als ein SVG-Pfad (je dunklem Modul ein Quadrat) mit Rand von vier Modulen - ohne HTML
 * aus Text; die Seite zeichnet den Pfad selbst.
 */
export function qrPath(text: string): { size: number; d: string } {
  const qr = encode(text, { ecc: 'M', border: 4 });
  const parts: string[] = [];
  qr.data.forEach((row, y) =>
    row.forEach((dark, x) => {
      if (dark) parts.push(`M${x} ${y}h1v1h-1z`);
    })
  );
  return { size: qr.size, d: parts.join('') };
}
