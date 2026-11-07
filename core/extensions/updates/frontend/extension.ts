import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Updates aus der App - eine Erweiterung des Core (`core.updates`): ihr Abschnitt steht unter
 * Einstellungen → Über (Platz `core.settings.updates`). Ist sie aus, fehlt er.
 */
export function register(): void {
  modules.register({
    id: 'core.updates',
    label: 'Updates',
    description: 'core.updates.description',
    icon: 'Package',
    href: '',
    order: 100,
    kind: 'system',
    builtin: true,
    contributions: {
      'core.settings.updates': () => import('./UpdatesSettings.svelte')
    },
    messages: { de, en }
  });
}
