import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Tickets per Mail (`tickets.mail`) - braucht das Modul Mail. Trägt den Hinweis „geht per Mail an …“
 * zum Ticket bei (`tickets.ticket`) und die Wahl der Postfächer zu den Einstellungen (`tickets.settings`).
 */
export function register(): void {
  modules.register({
    id: 'tickets.mail',
    label: 'tickets.mail.label',
    description: 'tickets.mail.description',
    icon: 'Mail',
    href: '',
    order: 102,
    kind: 'system',
    extends: 'tickets',
    builtin: true,
    contributions: {
      'tickets.ticket': () => import('./TicketMailHint.svelte'),
      'tickets.settings': () => import('./TicketMailSettings.svelte')
    },
    messages: { de, en }
  });
}
