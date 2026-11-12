/**
 * Der eine Weg zum Server - jede Anfrage aus `core/frontend/api/` geht hier durch.
 *
 * Vorher hatte jede Datei ihr eigenes `fetch`, und jede verschluckte einen
 * Netzfehler auf ihre Art: als Text in `error.message`, als `null`, als
 * geworfener Fehler. Ob der Server weg war oder nur eine Anfrage scheiterte,
 * konnte niemand mehr unterscheiden - also zeigte auch niemand an, dass die
 * Verbindung fehlt.
 *
 * Hier wird es an einer Stelle entschieden und gemeldet:
 *
 * - **kein Netz** (`fetch` wirft) und **502/503/504** (der Server oder der
 *   Proxy davor ist nicht da) → `down`
 * - jede andere Antwort → `up`; auch ein 404 heisst, der Server lebt
 * - der Kopf `X-Modulstack-Module-Disabled` → das Modul ist abgeschaltet
 *
 * Wer zuhört, ist der Shell überlassen (`shell/connection.svelte.ts`); diese
 * Datei kennt die Shell nicht.
 */

import { PRACTICE_HEADER, practice } from './practice.svelte.ts';
import { DEFAULT_LOCALE } from '#core/i18n/translate.ts';
import * as ui from '#core/i18n/messages/ui.ts';

export type ServerSignal =
  | { kind: 'practiced'; step: string | null }
  | { kind: 'up' }
  | { kind: 'down'; reason: 'network' | 'unavailable' }
  | { kind: 'module_disabled'; module: string };

type Listener = (signal: ServerSignal) => void;

const listeners = new Set<Listener>();

/** Auf Zeichen vom Server hören. Gibt die Abmeldung zurück. */
export function onServerSignal(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function emit(signal: ServerSignal): void {
  for (const listener of listeners) {
    try {
      listener(signal);
    } catch {
      /* Ein Zuhörer darf keine Anfrage scheitern lassen. */
    }
  }
}

/** Antworten, die heissen: dahinter ist gerade kein Server. */
const UNAVAILABLE = new Set([502, 503, 504]);

/** Der Kopf, mit dem der Server ein abgeschaltetes Modul meldet. */
export const MODULE_DISABLED_HEADER = 'X-Modulstack-Module-Disabled';

/**
 * Was ein Aufrufer zeigt, wenn das Netz weg ist - statt „Failed to fetch".
 * Die deutsche Fassung; geworfen wird `apiText('ui.api.offline')` in der
 * Sprache, die gerade gilt.
 */
export const OFFLINE_MESSAGE = 'Keine Verbindung zum Server.';

/**
 * Ein Text aus `messages/ui.ts` in der Sprache der Oberfläche.
 *
 * Nicht `t()`: das steckt in einer `.svelte.ts`, und die Tests laufen ohne
 * Svelte-Plugin - `http.ts` muss dort ladbar bleiben. Die Sprache, die gilt,
 * steht ohnehin an `<html lang>` (gesetzt von `language.set()` und `app.html`);
 * ohne DOM gilt die Vorgabe.
 */
export function apiText(key: keyof typeof ui.de): string {
  return (shownLanguage() === 'en' ? ui.en : ui.de)[key];
}

/** Die Sprache, die die Seite gerade zeigt (`<html lang>`); ohne DOM die Vorgabe. */
function shownLanguage(): string {
  return (typeof document === 'undefined' ? '' : document.documentElement.lang) || DEFAULT_LOCALE;
}

/**
 * Die Anfrage mit `Accept-Language` in der Sprache der Seite - der Server antwortet
 * darin (`core/backend/i18n/`). Sonst schickte der Browser seine eigene, und nach
 * „Englisch“ am deutschen Browser kämen die Meldungen weiter deutsch.
 */
export function withLanguage(init: RequestInit): RequestInit {
  const headers = new Headers(init.headers);
  if (!headers.has('Accept-Language')) headers.set('Accept-Language', shownLanguage());
  // Im Übungsmodus (Core 1.3.8) führt der Server alles aus und verwirft es.
  if (practice.active && !headers.has(PRACTICE_HEADER)) headers.set(PRACTICE_HEADER, '1');
  return { ...init, headers };
}

/**
 * `fetch` gegen die eigene API. Wirft wie `fetch` bei totem Netz - mit
 * `OFFLINE_MESSAGE` als Meldung -, meldet aber vorher `down`.
 */
export async function apiFetch(input: string, init: RequestInit = {}, retried = false): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(input, { credentials: 'same-origin', ...withLanguage(init) });
  } catch (error) {
    // Ein Abbruch durch den Aufrufer ist kein Netzfehler.
    if ((error as Error)?.name === 'AbortError') throw error;
    emit({ kind: 'down', reason: 'network' });
    throw new Error(apiText('ui.api.offline'));
  }

  if (UNAVAILABLE.has(response.status)) {
    emit({ kind: 'down', reason: 'unavailable' });
  } else {
    emit({ kind: 'up' });
  }
  // Geübt, nicht gespeichert - das Onboarding hakt den Schritt als geübt ab und sagt es.
  if (response.headers?.get?.(PRACTICE_HEADER) === '1' && !['GET', 'HEAD'].includes((init.method ?? 'GET').toUpperCase())) {
    emit({ kind: 'practiced', step: practice.step });
  }
  const disabled = response.headers?.get?.(MODULE_DISABLED_HEADER);
  if (disabled) emit({ kind: 'module_disabled', module: disabled });
  if (!retried && response.status === 403 && !input.startsWith('/api/auth/') && (await needsReauth(response))) {
    // Heikle Aktion, Anmeldung zu alt (`accounts/reauth.py`): einmal den Dialog, dann genau einmal
    // noch einmal - lehnt der Server wieder ab, kommt die Antwort durch, keine Schleife.
    const { requestReauth } = await import('#core/auth/reauthPrompt.svelte.ts');
    if (await requestReauth()) return apiFetch(input, init, true);
  }
  return response;
}

async function needsReauth(response: Response): Promise<boolean> {
  try {
    const data = (await response.clone().json()) as { code?: string } | null;
    return data?.code === 'reauth_required';
  } catch {
    return false;
  }
}

/**
 * Den Inhalt als JSON lesen - oder `null`.
 *
 * Eine 502 vom Proxy ist eine HTML-Seite. `JSON.parse` darauf warf vorher, und
 * auf der Seite stand „Unexpected token <" statt des Status.
 */
export async function readJson<T = unknown>(response: Response): Promise<T | null> {
  try {
    const text = await response.text();
    return text ? (JSON.parse(text) as T) : null;
  } catch {
    return null;
  }
}

/**
 * Die Meldung zu einer gescheiterten Antwort: was der Server sagt
 * (django-ninja schickt `{detail}`), sonst eine lesbare Zeile zum Status.
 */
export function failureMessage(response: Response, parsed: unknown): string {
  const body = parsed as { detail?: unknown; message?: unknown } | null;
  const said = body?.detail ?? body?.message;
  if (said !== undefined && said !== null) return String(said);
  if (UNAVAILABLE.has(response.status)) return apiText('ui.api.unavailable');
  return `HTTP ${response.status}`;
}
