import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { conversationGroups } from './nav';

/**
 * Gespräche - eine Erweiterung des CRM: Opening, Setting, Closing und Kundenmeetings mit Notizen
 * (aus Vorlagen), Transkripten und Aufnahmen. Sie trägt bei: den Abschnitt „Gespräche“ an der
 * Organisation (`crm.organization`), die Seite aller Gespräche und die Einzelansicht
 * (`/crm/gespraeche`, in der Seitenleiste über `sideGroups`) und ihre Einstellungen
 * (`crm.settings`). Ist sie aus, zeigt die Registry nichts davon.
 */
export function register(): void {
  modules.register({
    id: 'crm.gespraeche',
    label: 'crm.gespraeche.label',
    description: 'crm.gespraeche.description',
    icon: 'MessageSquare',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    pages: ['/crm/gespraeche'],
    sideGroups: { crm: conversationGroups },
    contributions: {
      'crm.organization': () => import('./OrganizationConversations.svelte'),
      'crm.settings': () => import('./GespraecheSettings.svelte')
    },
    messages: { de, en }
  });
}
