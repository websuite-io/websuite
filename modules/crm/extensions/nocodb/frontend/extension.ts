import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { nocodbGroups } from './nocodbNav.svelte';

/**
 * NocoDB - eine Erweiterung des CRM: Einstellungen und Abgleich (Platz `crm.settings`), die
 * gespiegelten Tabellen mit eigenen Seiten (`/crm/nocodb/…`) und in der Seitenleiste des CRM, und
 * „Aus NocoDB“ an der Organisation (Platz `crm.organization`) - je Person ihre Zeile, gelesen von
 * der Organisation (`external_data`, seit CRM 0.7), darunter die verknüpften Datensätze.
 */
export function register(): void {
  modules.register({
    id: 'crm.nocodb',
    label: 'NocoDB',
    description: 'crm.nocodb.description',
    icon: 'Database',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    pages: ['/crm/nocodb'],
    sideGroups: { crm: nocodbGroups },
    contributions: {
      'crm.settings': () => import('./NocoDBSettings.svelte'),
      'crm.organization': () => import('./OrganizationNocoDB.svelte')
    },
    messages: { de, en }
  });
}
