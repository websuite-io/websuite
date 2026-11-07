import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * n8n - eine Erweiterung von Automationen: dort laufen und dort bearbeitet man die Workflows.
 *
 * Sie meldet sich als `automationen.n8n` an, unsichtbar (`kind: 'system'`, `extends`), und bringt
 * ihre Einstellungen auf die Seite von Automationen (`automationen.settings`).
 */
export function register(): void {
  modules.register({
    id: 'automationen.n8n',
    label: 'n8n',
    description: 'automationen.n8n.description',
    icon: 'Workflow',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'automationen',
    builtin: true,
    contributions: {
      'automationen.settings': () => import('./N8nSettings.svelte')
    },
    messages: { de, en }
  });
}
