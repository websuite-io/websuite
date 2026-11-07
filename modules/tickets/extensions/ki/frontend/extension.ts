import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * KI-Vorschläge für Tickets - eine Erweiterung der Tickets mit `depends_on: ["ki"]`: der Knopf
 * „Vorschlag“ am Antwortfeld eines Tickets (Platz `tickets.reply.assist`, nur auf der Seite des
 * Teams), dazu (KI 0.3) der Entwurf der KI über dem Antwortfeld (`tickets.reply.draft`) und die
 * Einstellung „automatisch“ (`tickets.settings`). Den Kontext baut der Server
 * (`backend/context.py`). Die Tickets kennen die KI nicht.
 */
export function register(): void {
  modules.register({
    id: 'tickets.ki',
    label: 'tickets.ki.label',
    description: 'tickets.ki.description',
    icon: 'Sparkles',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'tickets',
    builtin: true,
    contributions: {
      'tickets.reply.assist': () => import('./ReplyAssist.svelte'),
      'tickets.reply.draft': () => import('./ReplyDraft.svelte'),
      'tickets.settings': () => import('./KiTicketSettings.svelte')
    },
    messages: { de, en }
  });
}
