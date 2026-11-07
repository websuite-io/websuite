/**
 * Die letzten Fehler der Seite - für „Fehler melden“, damit eine Meldung zeigt, was
 * schiefging, ohne dass jemand die Konsole öffnen muss. Nur Meldungstexte, gekürzt;
 * nie Daten aus Formularen oder Tabellen.
 */

const MAX = 10;
const errors: { time: string; message: string }[] = [];
let installed = false;

export function recordError(message: string): void {
  errors.push({ time: new Date().toISOString(), message: message.slice(0, 300) });
  if (errors.length > MAX) errors.shift();
}

export function recentErrors(): { time: string; message: string }[] {
  return [...errors];
}

/** Einmal beim Start: ungefangene Fehler und abgelehnte Promises mitschreiben. */
export function installErrorLog(): void {
  if (installed || typeof window === 'undefined') return;
  installed = true;
  window.addEventListener('error', (event) => recordError(event.message || String(event.error)));
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason;
    recordError(reason instanceof Error ? reason.message : String(reason));
  });
}
