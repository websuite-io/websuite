/**
 * Was auf diesem Server läuft - für die Info-Seite in den Einstellungen.
 * Gegenstück: `core/backend/platform/info.py`.
 */

import { apiFetch, failureMessage, readJson } from './http';

export interface ExtensionInfo {
  name: string;
  label: string;
  /** Englisch aus dem Manifest - `inLanguage(ext, 'label')` wählt. */
  label_en?: string;
  version: string;
  /** `extension.json` ließ sich nicht lesen. */
  error?: boolean;
  stage?: Stage;
  tested_core?: string;
}

/** Wie weit eine Fassung ist - `release`, solange `module.json` nichts anderes sagt. */
export type Stage = 'release' | 'beta' | 'alpha';

export interface ModuleInfo {
  name: string;
  label: string;
  label_en?: string;
  version: string;
  requires_core: string;
  depends_on: string[];
  extensions: ExtensionInfo[];
  stage?: Stage;
  /** Die höchste Core-Version, auf der es getestet wurde - leer: unbekannt. */
  tested_core?: string;
  /** Läuft ein neuerer Core, als getestet wurde? */
  untested?: boolean;
}

export interface PlatformInfo {
  /** `version` wie in `core/core.json` (für Vergleiche); `release` mit Stufe zum Anzeigen, etwa `1.3.0-beta.18`. */
  core: { version: string; release: string | null; homepage?: string };
  /** Leer in der Entwicklung, `beta` in der Beta. */
  channel: string;
  /** `version` und `stage` aus `product.json` - die eigene Version der App, getrennt vom Core. */
  product: { name: string; label: string; version?: string; stage?: 'release' | 'beta' | 'alpha'; homepage?: string };
  modules: ModuleInfo[];
  /** `container`: im Container die Vorsilbe seiner Einstellungen (`WEBSUITE` → `WEBSUITE_URL`), sonst leer. */
  runtime: {
    python: string;
    django: string;
    database: string;
    node: string | null;
    container?: string;
    /** Der Rust-Teil des Core (`core/native/`): da, abgeschaltet (`MODULSTACK_NATIVE=0`), Fassung. */
    native?: { enabled: boolean; available: boolean; version: string | null };
  };
}

/** Von Vite beim Bauen eingesetzt (`define` in `vite.config.ts`). */
declare const __MODULSTACK_FRONTEND__: { svelte: string; kit: string; vite: string; node?: string } | undefined;

export interface FrontendVersions {
  svelte: string;
  kit: string;
  vite: string;
  /** Node.js, mit dem gebaut wurde. */
  node?: string;
}

/** Svelte, SvelteKit, Vite und Node, mit denen diese Oberfläche gebaut ist. */
export function frontendVersions(): FrontendVersions {
  return typeof __MODULSTACK_FRONTEND__ !== 'undefined'
    ? __MODULSTACK_FRONTEND__
    : { svelte: '?', kit: '?', vite: '?' };
}

export async function loadInfo(): Promise<PlatformInfo> {
  const response = await apiFetch('/api/info');
  const parsed = await readJson<PlatformInfo>(response);
  if (!response.ok || !parsed) throw new Error(failureMessage(response, parsed));
  return parsed;
}
