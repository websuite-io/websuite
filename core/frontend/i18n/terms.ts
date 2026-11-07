import { browser } from '$app/env';
import { loadTermOverrides } from '#core/api/terms.ts';
import { setTermOverrides } from './i18n.svelte.ts';

/**
 * Die eigenen Begriffe dieser Instanz einmal je Seitenaufruf laden (Einstellungen → Begriffe,
 * Core 1.3.4) - auch vor der Anmeldung, die Anmeldeseite zeigt Texte. Ohne Antwort gilt der Katalog.
 */
let loaded = false;

export async function refreshTerms(force = false): Promise<void> {
  if (!browser || (loaded && !force)) return;
  loaded = true;
  try {
    setTermOverrides(await loadTermOverrides());
  } catch {
    /* Server weg oder alt: dann eben die Texte des Katalogs. */
  }
}
