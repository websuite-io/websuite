import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Zufriedenheit (`tickets.zufriedenheit`, Ticket 0.7) - eine Erweiterung der Tickets: nach „erledigt“
 * bewertet der Kunde mit 1 bis 5 Sternen. Im Portal am Anliegen (Platz `kundenportal.ticket`), über den
 * Link der Mail auf der Seite `/tickets/bewertung` (ohne Anmeldung), für das Team am Ticket
 * (`tickets.ticket`). Die Tickets kennen die Erweiterung nicht.
 */
export function register(): void {
  modules.register({
    id: 'tickets.zufriedenheit',
    label: 'tickets.zufriedenheit.label',
    description: 'tickets.zufriedenheit.description',
    icon: 'Star',
    // Die Seite aus der Mail - `public` gibt nur Seiten unter `href` frei.
    href: '/tickets/bewertung',
    order: 120,
    kind: 'system',
    extends: 'tickets',
    builtin: true,
    pages: ['/tickets/bewertung'],
    public: ['/tickets/bewertung'],
    contributions: {
      'tickets.ticket': () => import('./TicketRating.svelte'),
      'kundenportal.ticket': () => import('./PortalRating.svelte')
    },
    messages: { de, en }
  });
}
