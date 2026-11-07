import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Webhooks - eine Erweiterung des Core (`core.webhooks`): ihr Abschnitt steht unter
 * Einstellungen → Verbindungen → Webhooks (Platz `core.settings.webhooks`). Ist sie aus, fehlt er.
 */
export function register(): void {
  modules.register({
    id: 'core.webhooks',
    label: 'Webhooks',
    description: 'core.webhooks.description',
    icon: 'Link',
    href: '',
    order: 100,
    kind: 'system',
    builtin: true,
    contributions: {
      'core.settings.webhooks': () => import('./WebhooksSettings.svelte')
    },
    messages: { de, en }
  });
}
