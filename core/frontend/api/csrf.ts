/**
 * Djangos CSRF-Zeichen, aus dem Keks zurueckgelesen.
 *
 * Eigenes Modul, weil es ausserhalb von `restClient.ts` gebraucht wird: die
 * Konto-Handlungen in `account.ts` sprechen nicht den Tabellen-Dialekt und
 * gehen deshalb nicht durch dessen `request()`, brauchen aber dasselbe Zeichen.
 * Vorher war es modulprivat - und eine zweite Kopie davon waere genau die Art
 * Doppelung, die beim naechsten Umbau auseinanderlaeuft.
 */

/**
 * Django will das Zeichen aus dem Keks zurueckgeschickt bekommen, den es selbst
 * gesetzt hat. Der Keks ist genau dafuer absichtlich nicht HttpOnly.
 */
export function csrfToken(): string {
  if (typeof document === 'undefined') return '';
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/);
  return match ? decodeURIComponent(match[1]) : '';
}
