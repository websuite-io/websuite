import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Mails im CRM (`crm.mail`) - braucht das Modul Mail. Trägt die Karte „Mails“ zur Seite einer
 * Organisation bei (`crm.organization`); ist sie aus, zeigt die Registry nichts davon.
 */
export function register(): void {
  modules.register({
    id: 'crm.mail',
    label: 'crm.mail.label',
    description: 'crm.mail.description',
    icon: 'Mail',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    contributions: {
      'crm.organization': () => import('./OrganizationMails.svelte')
    },
    messages: { de, en }
  });
}
