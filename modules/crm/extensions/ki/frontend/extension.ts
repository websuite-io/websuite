import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * KI-Vorschläge im CRM - eine Erweiterung des CRM mit `depends_on: ["ki"]`: der Knopf „Vorschlag“
 * beim Schreiben einer E-Mail in der Chronik (Platz `crm.email.assist`). Den Kontext der Organisation
 * baut der Server (`backend/context.py`). Das CRM kennt die KI nicht.
 */
export function register(): void {
  modules.register({
    id: 'crm.ki',
    label: 'crm.ki.label',
    description: 'crm.ki.description',
    icon: 'Sparkles',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'crm',
    builtin: true,
    contributions: {
      'crm.email.assist': () => import('./EmailAssist.svelte')
    },
    messages: { de, en }
  });
}
