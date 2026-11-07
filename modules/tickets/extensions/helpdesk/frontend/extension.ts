import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Frappe Helpdesk - eine Erweiterung der Tickets: der Helpdesk ist die Quelle.
 *
 * Sie meldet sich als `tickets.helpdesk` an, unsichtbar (`kind: 'system'`, `extends`), bringt ihre
 * Einstellungen auf die Seite der Tickets (`tickets.settings`) und je einen Knopf „Im Helpdesk
 * öffnen“ an das Ticket (`tickets.ticket`) und über die Liste (`tickets.list.actions`).
 */
export function register(): void {
  modules.register({
    id: 'tickets.helpdesk',
    label: 'Frappe Helpdesk',
    description: 'tickets.helpdesk.description',
    icon: 'Headphones',
    href: '',
    order: 101,
    kind: 'system',
    extends: 'tickets',
    builtin: true,
    contributions: {
      'tickets.settings': () => import('./HelpdeskSettings.svelte'),
      'tickets.ticket': () => import('./OpenInHelpdesk.svelte'),
      'tickets.list.actions': () => import('./OpenInHelpdesk.svelte')
    },
    messages: { de, en }
  });
}
