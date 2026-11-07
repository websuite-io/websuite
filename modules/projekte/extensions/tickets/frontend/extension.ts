import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Tickets an Projekten - eine Erweiterung der Projekte: am Ticket das Projekt wählen (Platz
 * `tickets.ticket`), beim Anlegen eines Tickets ebenso (Platz `tickets.ticket.project`), am Projekt
 * seine Tickets in der Seitenleiste „Verbindungen“ sehen (Platz `projekte.project.links`). Solange sie an ist, hat jedes Ticket mit
 * Organisation ein Projekt - ohne Wahl „Support“ (Nummern Stufe 3). Braucht das Modul Tickets
 * (`depends_on` in `extension.json`).
 */
export function register(): void {
  modules.register({
    id: 'projekte.tickets',
    label: 'Tickets an Projekten',
    description: 'projekte.tickets.description',
    icon: 'Ticket',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'projekte',
    builtin: true,
    contributions: {
      'tickets.ticket': () => import('./TicketProject.svelte'),
      'tickets.ticket.project': () => import('./NewTicketProject.svelte'),
      'projekte.project.links': () => import('./ProjectTickets.svelte')
    },
    backupLabels: {
      projekte_ticket_links: 'projekte.backup.ticketLinks'
    },
    messages: { de, en }
  });
}
