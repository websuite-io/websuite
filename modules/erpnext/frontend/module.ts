import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Buchhaltung meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`. Das Modul
 * heisst nach seiner Aufgabe; ERPNext ist die Verbindung dahinter (`docs/roadmap/v1-3/anbieter.md`).
 *
 * Auf der Seite einer Organisation im CRM stehen ihre Rechnungen über einen Beitrag
 * (`crm.organization`); die App zeigt die offenen Posten. Im Formular einer Leistung wählt sie die
 * Rechnungen dazu (`leistungen.service.invoices`) - nur über den Platz, ohne das Modul zu kennen.
 */
export function register(): void {
  modules.register({
    id: 'erpnext',
    label: 'erpnext.module.label',
    description: 'erpnext.description',
    icon: 'Receipt',
    href: '/erpnext',
    settingsHref: '/erpnext/einstellungen',
    help: {
      '/erpnext': 'module/erpnext/hilfe/',
      '/erpnext/einstellungen': 'module/erpnext/hilfe/#einrichten'
    },
    order: 29,
    builtin: true,
    contributions: {
      'crm.organization': () => import('./components/OrganizationInvoices.svelte'),
      'leistungen.service.invoices': () => import('./components/ServiceInvoicePicker.svelte')
    },
    messages: { de, en }
  });
}
