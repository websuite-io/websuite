import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Leistungen melden sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Auf der Seite einer Organisation im CRM stehen ihre Leistungen über einen Beitrag
 * (`contributions`): das CRM bietet den Platz `crm.organization` an und weiss nichts von ihnen.
 */
export function register(): void {
  modules.register({
    id: 'leistungen',
    label: 'leistungen.module.label',
    description: 'leistungen.description',
    icon: 'Package',
    href: '/leistungen',
    // Erste Schritte (Core 1.3.8, Onboarding): erledigt per Prüfung in apps.py; anlegen lässt sich üben.
    onboarding: [
      { id: 'leistungen.produkt-anlegen', target: 'leistungen.produkt-neu', title: 'leistungen.onboarding.product', hint: 'leistungen.onboarding.product.hint', href: '/leistungen/produkte', practice: true, order: 10 },
      { id: 'leistungen.leistung-anlegen', target: 'leistungen.neu', title: 'leistungen.onboarding.service', hint: 'leistungen.onboarding.service.hint', href: '/leistungen', practice: true, order: 20 }
    ],
    order: 26,
    builtin: true,
    help: {
      '/leistungen': 'module/leistungen/hilfe/',
      '/leistungen/produkte': 'module/leistungen/hilfe/#produkte',
      '/leistungen/leistung/*': 'module/leistungen/hilfe/#die-seite-einer-leistung'
    },
    contributions: {
      'crm.organization': () => import('./components/OrganizationServices.svelte')
    },
    backupLabels: {
      leistungen_products: 'leistungen.backup.products',
      leistungen_services: 'leistungen.backup.services'
    },
    messages: { de, en }
  });
}
