import { Receipt } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { hasInvoicePage } from './nav.svelte';

/**
 * Rechnungen im Portal - eine Erweiterung des Kunden-Portals: die gebuchten Rechnungen der eigenen
 * Organisation, mit PDF. Rechnungen gehören zu einer Leistung:
 *
 * - offene und überfällige auf der Übersicht (`kundenportal.portal.top`)
 * - die einer Leistung auf deren Seite (`kundenportal.leistung`, Props `invoiceNumbers`)
 * - die ohne Leistung unten auf der Seite „Leistungen“ (`kundenportal.leistungen.unassigned`, Props `assigned`)
 *
 * Schaltet ein Admin „Eigene Seite Rechnungen“ ein (`kundenportal.settings`, in den Einstellungen
 * des CRM), kommt die Seite `/kundenportal/rechnungen` mit allen dazu, samt Eintrag in der
 * Seitenleiste. Braucht die Buchhaltung (`depends_on` in `extension.json`).
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.rechnungen',
    label: 'Rechnungen im Portal',
    description: 'kundenportal.rechnungen.description',
    icon: 'Receipt',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    pages: ['/kundenportal/rechnungen'],
    // Der Eintrag in der Seitenleiste des Portals (`PortalLayout`) - nur mit eigener Seite und Rechnungen.
    sideGroups: {
      kundenportal: () =>
        !hasInvoicePage() ? [] : [{ items: [{ id: 'rechnungen', label: t('kundenportal.rechnungen.title'), href: '/kundenportal/rechnungen', icon: Receipt }] }]
    },
    contributions: {
      'kundenportal.portal.top': () => import('./InvoiceList.svelte'),
      'kundenportal.leistung': () => import('./ServiceInvoices.svelte'),
      'kundenportal.leistungen.unassigned': () => import('./UnassignedInvoices.svelte'),
      'kundenportal.settings': () => import('./RechnungenSettings.svelte')
    },
    messages: { de, en }
  });
}
