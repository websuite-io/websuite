import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * API-Schlüssel - eine Erweiterung des Core (`core.api_keys`): API-Adresse, Beispiel und eigene
 * Schlüssel unter Einstellungen → Schnittstellen (Platz `core.settings.interfaces`), nach MCP.
 * Ist sie aus, fehlt der Abschnitt, und kein Schlüssel gilt.
 */
export function register(): void {
  modules.register({
    id: 'core.api_keys',
    label: 'API-Schlüssel',
    description: 'core.api_keys.description',
    icon: 'KeyRound',
    href: '',
    order: 110,
    kind: 'system',
    builtin: true,
    contributions: {
      'core.settings.interfaces': () => import('./KeysSettings.svelte')
    },
    messages: { de, en }
  });
}
