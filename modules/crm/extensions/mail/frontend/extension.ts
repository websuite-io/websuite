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
    // Erste Schritte im CRM (Core 1.3.8): nur mit dieser Erweiterung, nur für Administratoren.
    onboarding: [
      { id: 'crm.mail.postfach', title: 'crm.mail.onboarding.mailbox', hint: 'crm.mail.onboarding.mailbox.hint', href: '/mail/einstellungen', admin: true, order: 35 }
    ],
    messages: { de, en }
  });
}
