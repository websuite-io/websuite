import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Tickets melden sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Auf der Seite einer Organisation im CRM stehen die Tickets über einen Beitrag
 * (`contributions`): das CRM bietet den Platz `crm.organization` an und weiss nichts
 * von den Tickets - ohne dieses Modul bleibt er leer.
 */
export function register(): void {
  modules.register({
    id: 'tickets',
    label: 'Tickets',
    description: 'tickets.description',
    icon: 'Ticket',
    href: '/tickets',
    settingsHref: '/tickets/einstellungen',
    // Erste Schritte (Core 1.3.8, Onboarding): erledigt per Prüfung in apps.py; anlegen lässt sich üben.
    onboarding: [
      { id: 'tickets.ticket-anlegen', target: 'tickets.neu', title: 'tickets.onboarding.ticket', hint: 'tickets.onboarding.ticket.hint', href: '/tickets', practice: true, order: 10 },
      { id: 'tickets.antworten', title: 'tickets.onboarding.reply', hint: 'tickets.onboarding.reply.hint', href: '/tickets', practice: true, order: 20 },
      { id: 'tickets.einstellungen', title: 'tickets.onboarding.settings', hint: 'tickets.onboarding.settings.hint', href: '/tickets/einstellungen', admin: true, manual: true, order: 40 }
    ],
    order: 25,
    builtin: true,
    // Nutzer-Hilfe (Ticket 0.6): „?“ in der Kopfzeile öffnet die passende Stelle.
    help: {
      '/tickets': 'module/tickets/hilfe/',
      '/tickets/ticket/*': 'module/tickets/hilfe/#antworten-mit-textbausteinen',
      '/tickets/einstellungen': 'module/tickets/hilfe/#einrichten'
    },
    contributions: {
      'crm.organization': () => import('./components/OrganizationTickets.svelte')
    },
    backupLabels: {
      tickets_tickets: 'tickets.backup.tickets',
      tickets_events: 'tickets.backup.events',
      tickets_attachments: 'tickets.backup.attachments'
    },
    messages: { de, en }
  });
}
