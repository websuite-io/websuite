import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { boardOptions } from './boards.svelte';
import type { DeckConfig } from './deck';

/**
 * Deck-Aufgaben - eine Erweiterung des Dashboards: die Karten eines Boards aus Nextcloud Deck,
 * wie die Deck-Erweiterung von Glance. Getrennt von `tickets.nextcloud_deck`: wer Deck nur für
 * Aufgaben nutzt, braucht keine Tickets.
 */
export function register(): void {
  modules.register({
    id: 'dashboard.nextcloud',
    label: 'Deck-Aufgaben',
    description: 'dashboard.nextcloud.description',
    icon: 'Kanban',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    contributions: {
      // Welche davon alle Konten sehen - unter Einstellungen → Verbindungen, bei der Verbindung
      // `nextcloud` (nur Administratoren; das Dashboard hat keine eigene Einstellungsseite).
      'core.settings.connections': () => import('./DeckSharing.svelte')
    },
    widgets: [
      {
        type: 'dashboard.nextcloud.deck',
        title: 'dashboard.nextcloud.deck.title',
        description: 'dashboard.nextcloud.deck.description',
        icon: 'Kanban',
        category: 'info',
        sizes: ['m', 's', 'l'],
        minSize: { w: 3, h: 2 },
        load: () => import('./DeckWidget.svelte'),
        config: [
          { key: 'board', label: 'dashboard.nextcloud.deck.board', type: 'select', options: boardOptions },
          { key: 'stacks', label: 'dashboard.nextcloud.deck.stacks', type: 'text', placeholder: 'dashboard.nextcloud.deck.stacksPlaceholder' },
          { key: 'mine', label: 'dashboard.nextcloud.deck.mine', type: 'boolean' },
          { key: 'user', label: 'dashboard.nextcloud.deck.user', type: 'text', placeholder: 'dashboard.nextcloud.deck.userPlaceholder' },
          { key: 'limit', label: 'dashboard.nextcloud.deck.limit', type: 'number', min: 1, max: 50 }
        ],
        // Das Board ist eine Kennung dieser Instanz (`<verbindung>:<board>`) - in einer anderen gibt es
        // die Verbindung nicht; dann bleibt das Widget, bis jemand ein Board wählt.
        configSchema: {
          board: { type: 'string', max: 100 },
          stacks: { type: 'string', max: 500 },
          mine: { type: 'boolean' },
          user: { type: 'string', max: 100 },
          limit: { type: 'number', min: 1, max: 50 }
        },
        defaults: { board: '', stacks: '', mine: false, user: '', limit: 10 } satisfies DeckConfig
      }
    ],
    messages: { de, en }
  });
}
