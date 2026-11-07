import { Package } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { hasServices } from './nav.svelte';

/**
 * Leistungen im Portal - eine Erweiterung des Kunden-Portals: was die eigene Organisation gekauft
 * hat, nach Projekten gruppiert (seit 25.10.2026; die Projekte kommen mit, der eigene Bereich
 * „Projekte“ entfällt), auf der Übersicht (laufende), auf einer eigenen Seite (alle) und je Leistung auf einer Seite
 * (`/kundenportal/leistungen/<id>`, unter `pages` über den Präfix). Plätze für andere Erweiterungen:
 * `kundenportal.leistung` (Props `invoiceNumbers`) auf der Seite einer Leistung und
 * `kundenportal.leistungen.unassigned` (Props `assigned`) unten auf der Seite „Leistungen“ - etwa für
 * die Rechnungen. Braucht die Module Leistungen und Projekte (`depends_on` in `extension.json`).
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.leistungen',
    label: 'Leistungen im Portal',
    description: 'kundenportal.leistungen.description',
    icon: 'Package',
    href: '',
    order: 95,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    pages: ['/kundenportal/leistungen'],
    // Der Eintrag in der Seitenleiste des Portals (`PortalLayout`) - nur mit Leistungen oder Projekten.
    sideGroups: {
      kundenportal: () => (!hasServices() ? [] : [{ items: [{ id: 'leistungen', label: t('kundenportal.leistungen.title'), href: '/kundenportal/leistungen', icon: Package }] }])
    },
    contributions: {
      'kundenportal.portal.top': () => import('./ServiceList.svelte')
    },
    messages: { de, en }
  });
}
