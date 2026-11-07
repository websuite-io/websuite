/**
 * Der Link aus der Mail „Neue E-Mail-Adresse bestätigen“ (0.6): `/kundenportal/konto#email=<geheimnis>`.
 *
 * `stash` merkt das Geheimnis in `sessionStorage` und nimmt es sofort aus der Adressleiste - so übersteht
 * es den Umweg über die Anmeldung, und es landet in keinem Verlauf. `take` gibt es einmal heraus.
 */
const KEY = 'kundenportal.emailSecret';
const PREFIX = '#email=';

let fallback = '';

export function secretFromHash(hash: string): string {
  return hash.startsWith(PREFIX) ? hash.slice(PREFIX.length).trim().slice(0, 200) : '';
}

export function stash(location: Location = window.location): void {
  const secret = secretFromHash(location.hash);
  if (!secret) return;
  fallback = secret;
  try {
    sessionStorage.setItem(KEY, secret);
  } catch {
    /* ohne Speicher bleibt es für diese Seite */
  }
  history.replaceState(history.state, '', location.pathname + location.search);
}

export function take(): string {
  let secret = fallback;
  try {
    secret = sessionStorage.getItem(KEY) ?? secret;
    sessionStorage.removeItem(KEY);
  } catch {
    /* siehe oben */
  }
  fallback = '';
  return secret;
}
