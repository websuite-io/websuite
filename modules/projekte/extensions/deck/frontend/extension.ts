import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Nextcloud Deck - eine Erweiterung der Projekte: je Projekt ein Board in Deck. Unter „Verbindungen“ auf der
 * Projektseite steht es als Link, Administratoren wählen es dort (Platz `projekte.project.links`); aufgeklappte
 * Meilensteine (`projekte.milestone.open`) und die Aufgabe (`projekte.task.open`) bekommen „In Deck öffnen“.
 * Seit 0.2 der Schalter „Aufgaben mit Karten abgleichen“ in den Einstellungen der Projekte (`projekte.settings`).
 * Ist sie aus, zeigt die Registry nichts davon.
 */
export function register(): void {
  modules.register({
    id: 'projekte.deck',
    label: 'Nextcloud Deck',
    description: 'projekte.deck.description',
    icon: 'Kanban',
    href: '',
    order: 104,
    kind: 'system',
    extends: 'projekte',
    builtin: true,
    contributions: {
      'projekte.project.links': () => import('./ProjectBoard.svelte'),
      'projekte.milestone.open': () => import('./OpenInDeck.svelte'),
      'projekte.task.open': () => import('./OpenInDeck.svelte'),
      'projekte.settings': () => import('./SyncSettings.svelte')
    },
    backupLabels: {
      projekte_deck_boards: 'projekte.deck.backup.boards',
      projekte_deck_cards: 'projekte.deck.backup.cards',
      projekte_deck_stacks: 'projekte.deck.backup.stacks'
    },
    messages: { de, en }
  });
}
