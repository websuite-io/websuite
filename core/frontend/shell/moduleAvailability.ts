import { enabledIds, loadEnabledIds, loadModules } from '#core/api/modules.ts';
import { onServerSignal } from '#core/api/http.ts';
import { loadLooks } from '#core/api/looks.ts';
import { modules } from './registry.svelte';

/**
 * Die Registry auf den Stand des Servers bringen: welche Module eingeschaltet sind.
 *
 * Scheitert die Anfrage, bleibt der bisherige Stand - lieber ein Modul zu viel
 * im Menü, dessen Anfragen dann die Tür in `module_gate.py` abweist, als eine
 * leere App, weil die Verbindung kurz weg war.
 */
export async function refreshAvailableModules(): Promise<void> {
  try {
    const { modules: list, core, product } = await loadModules();
    rememberAvailable(enabledIds(list, core, product));
    modules.setForbidden(list.filter((m) => m.enabled && m.allowed === false).map((m) => m.name));
  } catch {
    // Ein Portal-Konto darf die Liste nicht sehen - es bekommt nur, was an ist, für sein Portal
    // (sonst kennte die Hülle nur das Produkt und keine Erweiterungen).
    try {
      rememberAvailable(await loadEnabledIds());
    } catch {
      /* Bisheriger Stand bleibt. */
    }
  }
  await refreshLooks();
}

/**
 * Für ein Portal-Konto: nur die Kennungen, die für sein Portal an sind (`/api/modules/enabled`) -
 * die volle Liste darf es nicht sehen. Ohne das kennte die Hülle nur das Produkt und keine
 * Erweiterungen des Portals.
 */
export async function refreshPortalModules(): Promise<void> {
  try {
    rememberAvailable(await loadEnabledIds());
  } catch {
    /* Bisheriger Stand bleibt. */
  }
}

/** Eigene Namen und Symbole (Einstellungen → Module und Apps) holen - ohne Antwort bleiben die mitgelieferten. */
export async function refreshLooks(): Promise<void> {
  try {
    modules.setLooks(await loadLooks());
  } catch {
    /* Bisheriger Stand bleibt. */
  }
}

const STORAGE_KEY = 'modulstack-modules';

/** Setzen und für den nächsten Start merken. */
export function rememberAvailable(ids: string[]): void {
  modules.setAvailable(ids);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(ids));
  } catch {
    /* Privates Fenster: dann gilt beim nächsten Start das Produkt. */
  }
}

/**
 * Der Stand beim Start, bevor der Server geantwortet hat: der zuletzt gesehene,
 * sonst `fallback` (die Module des Produkts). Ohne das zeigte ein direkt
 * aufgerufenes, abgeschaltetes Modul einen Lidschlag lang seine Seite - und die
 * schickte schon Anfragen, die die Tür dann abweist.
 */
export function restoreAvailable(fallback: string[]): void {
  let ids = fallback;
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null');
    if (Array.isArray(saved) && saved.every((id) => typeof id === 'string')) ids = saved;
  } catch {
    /* Kein gespeicherter Stand. */
  }
  modules.setAvailable(ids);
}

/**
 * Meldet der Server ein Modul als abgeschaltet (auf einem anderen Gerät, in
 * einem anderen Tab), die Liste neu holen. Gibt die Abmeldung zurück.
 */
export function followModuleSignals(): () => void {
  return onServerSignal((signal) => {
    if (signal.kind === 'module_disabled' && modules.isAvailable(signal.module)) {
      void refreshAvailableModules();
    }
  });
}
