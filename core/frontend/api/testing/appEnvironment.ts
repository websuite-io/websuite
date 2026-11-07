/**
 * Ersatz für `$app/env` (bis SvelteKit 2 `$app/environment`) unter dem Testläufer.
 *
 * SvelteKit erzeugt dieses Modul beim Bauen; ohne das SvelteKit-Plugin - und das
 * fehlt hier mit Absicht, siehe `vitest.config.ts` - muss es gestellt werden.
 *
 * `browser: false` ist nicht nur ein Platzhalter, sondern die Wahrheit: die
 * Tests laufen unter `environment: node`, es gibt kein `document`, kein
 * `localStorage` und kein `matchMedia`. Jeder Store, der das hier liest, hält
 * sich daran und greift nicht ins Leere.
 */
export const browser = false;
export const dev = false;
export const building = false;
export const version = 'test';
