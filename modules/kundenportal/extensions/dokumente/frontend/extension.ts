import { FileText } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Dokumente im Portal - eine Erweiterung des Kunden-Portals (1.0): die Seite `/kundenportal/dokumente`
 * mit Eintrag in der Seitenleiste, die Karte „Dokumente im Portal“ an der Organisation im CRM
 * (`crm.organization`) und der Schalter „Kunden dürfen hochladen“ in den Einstellungen
 * (`kundenportal.settings`).
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.dokumente',
    label: 'Dokumente im Portal',
    description: 'kundenportal.dokumente.description',
    icon: 'FileText',
    href: '',
    order: 115,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    pages: ['/kundenportal/dokumente'],
    sideGroups: {
      kundenportal: () => [{ items: [{ id: 'dokumente', label: t('kundenportal.dokumente.title'), href: '/kundenportal/dokumente', icon: FileText }] }]
    },
    contributions: {
      'crm.organization': () => import('./OrganizationDocuments.svelte'),
      'kundenportal.settings': () => import('./DocumentsSettings.svelte')
    },
    messages: { de, en }
  });
}
