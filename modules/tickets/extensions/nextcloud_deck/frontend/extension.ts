import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Nextcloud Deck - eine Erweiterung der Tickets: Deck ist die Quelle.
 *
 * Sie meldet sich als `tickets.nextcloud_deck` an, unsichtbar (`kind: 'system'`, `extends`), und
 * bringt ihre Einstellungen auf die Seite der Tickets (`tickets.settings`).
 */
export function register(): void {
  modules.register({
    id: 'tickets.nextcloud_deck',
    label: 'Nextcloud Deck',
    description: 'tickets.nextcloud_deck.description',
    icon: 'Kanban',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'tickets',
    builtin: true,
    contributions: {
      'tickets.settings': () => import('./DeckSettings.svelte')
    },
    messages: { de, en }
  });
}
