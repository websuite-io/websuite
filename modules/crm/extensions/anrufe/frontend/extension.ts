import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Anrufe - eine Erweiterung des CRM: Organisationen der Reihe nach anrufen (`/crm/anrufen`), das
 * Skript daneben, Anrufarten mit dem Status, der aus einem Ergebnis folgt. Braucht „Skript üben“.
 *
 * Das CRM bietet die Plätze, die Erweiterung füllt sie: „Anrufe starten“ über der Liste
 * (`crm.leads.actions`), „Mit Skript anrufen“ an der Organisation (`crm.organization.actions`;
 * seit CRM 0.7 dort statt am Lead, der in ihr aufgeht), das eigene Skript je
 * Anrufart für jedes Konto (`crm.settings.account`) und die Anrufarten für Admins (`crm.settings`).
 */
export function register(): void {
  modules.register({
    id: 'crm.anrufe',
    label: 'Anrufe',
    description: 'crm.anrufe.description',
    icon: 'Phone',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    // Nur die Anrufansicht; `/crm/lead/<id>/anruf` leitet dorthin weiter.
    pages: ['/crm/anrufen'],
    contributions: {
      'crm.leads.actions': () => import('./StartCalls.svelte'),
      'crm.organization.actions': () => import('./CallLeadButton.svelte'),
      'crm.settings.account': () => import('./CallScriptsSettings.svelte'),
      'crm.settings': () => import('./CallTypesSettings.svelte')
    },
    messages: { de, en }
  });
}
