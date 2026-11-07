/**
 * Die Vollbild-App in der Kopfzeile - neben dem Dashboard, vor den Fenstern.
 *
 * Es gibt höchstens eine. Wer eine App öffnet, ersetzt die vorige; wer zum Dashboard wechselt,
 * behält sie als Reiter (mit der zuletzt besuchten Seite) und kommt mit einem Klick zurück.
 * Erst „Schließen“ oder „Als Fenster öffnen“ nimmt sie aus der Leiste.
 */

import { isEmbedded } from './windowManager.svelte';
import { restoreAppTab } from './appTab';

export { tabKey } from './appTab';

/** Übersteht das Neuladen wie die Fenster - im Speicher dieses Tabs, nicht im Rahmen. */
const SESSION_KEY = 'modulstack.appTab';
const persistent = typeof window !== 'undefined' && !isEmbedded();

function stored(): { key: string; href: string } | null {
  if (!persistent) return null;
  try {
    return restoreAppTab(JSON.parse(sessionStorage.getItem(SESSION_KEY) ?? 'null'));
  } catch {
    return null;
  }
}

function save(value: { key: string; href: string } | null) {
  if (!persistent) return;
  try {
    if (value) sessionStorage.setItem(SESSION_KEY, JSON.stringify(value));
    else sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // Speicher gesperrt - dann nur bis zum Neuladen.
  }
}

let remembered = $state<{ key: string; href: string } | null>(stored());

export const appTab = {
  get value() {
    return remembered;
  },
  remember(key: string, href: string) {
    // Den neuen Wert nicht aus `remembered` zurücklesen: wer aus einem Effekt ruft, hinge
    // sonst an dem, was er gerade schreibt, und liefe endlos.
    const value = { key, href };
    remembered = value;
    save(value);
  },
  forget() {
    remembered = null;
    save(null);
  }
};
