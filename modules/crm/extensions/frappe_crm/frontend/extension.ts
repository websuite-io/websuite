import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Frappe CRM - eine Erweiterung des CRM: die WebSuite führt, Frappe CRM bekommt eine Kopie.
 *
 * Sie meldet sich als `crm.frappe_crm` an, unsichtbar (`kind: 'system'`, `extends`), bringt ihre
 * Einstellungen auf die Seite des CRM (`crm.settings`) und die Knöpfe „In Frappe CRM öffnen“ für
 * Organisation und Deal an der Organisation (`crm.organization.actions`; seit CRM 0.9 ein Deal je
 * Organisation, der Platz `crm.lead.actions` ist entfallen).
 */
export function register(): void {
  modules.register({
    id: 'crm.frappe_crm',
    label: 'Frappe CRM',
    description: 'crm.frappe_crm.description',
    icon: 'Building2',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    contributions: {
      'crm.settings': () => import('./FrappeCrmSettings.svelte'),
      'crm.organization.actions': () => import('./OpenInFrappeCrm.svelte')
    },
    messages: { de, en }
  });
}
