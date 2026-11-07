import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Kampagnen melden sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Auf der Organisationsseite im CRM steht die Herkunft aller ihrer Einsendungen über einen Beitrag
 * (`crm.organization`): das CRM bietet den Platz an und weiss nichts
 * von den Kampagnen.
 */
export function register(): void {
  modules.register({
    id: 'kampagnen',
    label: 'kampagnen.module.label',
    description: 'kampagnen.description',
    icon: 'ChartColumn',
    href: '/kampagnen',
    // Einstellungen → Module führt hierher: die Erweiterungen (Umami) schalten sich im Modul (Kampagnen 1.0).
    settingsHref: '/kampagnen/einstellungen',
    order: 28,
    builtin: true,
    help: {
      '/kampagnen': 'module/kampagnen/hilfe/',
      '/kampagnen/einsendungen': 'module/kampagnen/hilfe/#einsendungen',
      '/kampagnen/formulare': 'module/kampagnen/hilfe/#ein-formular-anbinden',
      '/kampagnen/einstellungen': 'module/kampagnen/hilfe/#einstellungen'
    },
    contributions: {
      'crm.organization': () => import('./components/OrganizationAttribution.svelte')
    },
    // Spalten und Filter in der Liste des CRM (Organisationen, seit CRM 0.7) - der erste Kontakt,
    // gesetzt beim Webhook an der Organisation (`set_organization_attributes`).
    listFields: {
      'crm.organizations': [
        { key: 'kampagne', label: 'kampagnen.field.campaign', column: 'attributes.kampagnen.utm_campaign' },
        { key: 'medium', label: 'kampagnen.field.medium', column: 'attributes.kampagnen.utm_medium' }
      ]
    },
    backupLabels: {
      kampagnen_attributions: 'kampagnen.backup.attributions'
    },
    messages: { de, en }
  });
}
