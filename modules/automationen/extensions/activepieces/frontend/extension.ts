import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Activepieces - eine Erweiterung von Automationen: dort laufen und dort bearbeitet man die Flows.
 *
 * Sie meldet sich als `automationen.activepieces` an, unsichtbar (`kind: 'system'`, `extends`), und
 * bringt ihre Einstellungen auf die Seite von Automationen (`automationen.settings`).
 */
export function register(): void {
  modules.register({
    id: 'automationen.activepieces',
    label: 'Activepieces',
    description: 'automationen.activepieces.description',
    icon: 'Workflow',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'automationen',
    builtin: true,
    contributions: {
      'automationen.settings': () => import('./ActivepiecesSettings.svelte')
    },
    messages: { de, en }
  });
}
