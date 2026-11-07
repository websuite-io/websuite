import { derived, get, writable } from 'svelte/store';
import { goto } from '$app/navigation';
import { browser } from '$app/env';
import { db } from '#core/api/db.ts';

/**
 * Wer angemeldet ist.
 *
 * Unbekannt, bis `/api/auth/me` geantwortet hat - die Wächter in den Seiten
 * müssen darauf warten, statt zur Anmeldeseite zu springen, solange die Frage
 * noch offen ist. Genau dafür ist `authResolved` da.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type User = any;

export const currentUser = writable<User | null>(null);

/**
 * False until the first answer is in. Every page guard reads this: without
 * it a reload would throw a signed-in person back to the login screen for
 * the length of one request.
 */
export const authResolved = writable(false);

/**
 * Darf dieses Konto Daten exportieren - Sicherung, Exporte als Datei, API-Schlüssel, MCP? Admins
 * immer, sonst mit dem Recht `core.export` (`platform/exports.py`). Der Server prüft dasselbe;
 * hier nur, damit die Knöpfe ohne Recht gar nicht erst erscheinen.
 */
export const canExport = derived(currentUser, (user) => !!user?.can_export);

if (browser) {
  db.auth.onAuthStateChange((_event, session) => {
    currentUser.set(session?.user ?? null);
    authResolved.set(true);
  });
}

/**
 * Waits until the first answer about who is signed in has arrived.
 *
 * Without this every page guard fires on the tick before `/api/auth/me`
 * replies and throws a signed-in person out to the login screen on every
 * reload - the redirect being fast enough to look like a bug in the session,
 * not in the guard.
 */
export function waitForAuth(): Promise<void> {
  if (get(authResolved)) return Promise.resolve();

  return new Promise((resolve) => {
    const stop = authResolved.subscribe((resolved) => {
      if (!resolved) return;
      // Unsubscribe may not exist yet when the store is already true.
      queueMicrotask(() => stop());
      resolve();
    });
  });
}

/** The guard every page uses: wait, then send anonymous visitors to sign in. */
export async function requireUser(): Promise<User | null> {
  await waitForAuth();
  const user = get(currentUser);
  if (!user) {
    // Aus einem Portal in die Anmeldung des Portals (E-Mail, dann Passwort oder Code).
    const { modules } = await import('#core/shell/registry.svelte.ts');
    const { loginPath } = await import('#core/auth/portalLogin.ts');
    await goto(loginPath(location.pathname, modules.portalPaths()));
  }
  return user;
}

/** `signIn`/`signInWithLink`: der erste Faktor stimmt, jetzt der Code aus der App (`TwoFactorStep.svelte`). */
export const SECOND_FACTOR = Symbol('two_factor');

export async function signIn(username: string, password: string): Promise<string | null | typeof SECOND_FACTOR> {
  const result = await db.auth.signInWithPassword({ username, password });
  const { data, error } = result;
  if (error) return error.message;
  if ((result as { twoFactor?: boolean }).twoFactor) return SECOND_FACTOR;
  currentUser.set(data.user);
  authResolved.set(true);
  return null;
}

/**
 * Mit dem Anmeldelink eines Portal-Kontos anmelden (`/api/auth/link`). Gibt eine Meldung zurück,
 * wenn es nicht ging - sonst `null`, und `currentUser` ist gesetzt.
 */
export async function signInWithLink(secret: string): Promise<string | null | typeof SECOND_FACTOR> {
  const { apiFetch, failureMessage, readJson } = await import('#core/api/http.ts');
  const { csrfToken } = await import('#core/api/csrf.ts');
  // Login-CSRF wie bei `/auth/login`: ohne Keks erst holen (`/auth/config` setzt ihn).
  if (!csrfToken()) await apiFetch('/api/auth/config');
  const response = await apiFetch('/api/auth/link', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: JSON.stringify({ secret })
  });
  const data = await readJson<User>(response);
  if (!response.ok || !data) return failureMessage(response, data);
  if (data.two_factor === true) return SECOND_FACTOR;
  currentUser.set(data);
  authResolved.set(true);
  return null;
}

export async function signOut(): Promise<void> {
  await db.auth.signOut();
  currentUser.set(null);
}
