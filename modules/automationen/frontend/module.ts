import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Automationen meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Die Programme (n8n …) sind Erweiterungen; ihre Einstellungen stehen im Platz
 * `automationen.settings`.
 */
export function register(): void {
  modules.register({
    id: 'automationen',
    label: 'automationen.module.label',
    description: 'automationen.description',
    icon: 'Workflow',
    href: '/automationen',
    settingsHref: '/automationen/einstellungen',
    order: 80,
    builtin: true,
    help: {
      '/automationen': 'module/automationen/hilfe/',
      '/automationen/einstellungen': 'module/automationen/hilfe/#einrichten'
    },
    messages: { de, en }
  });
}
