import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * KI im Portal (KI 0.3) - eine Erweiterung des Kunden-Portals mit `depends_on: ["ki"]`: der Chat
 * „Fragen Sie uns“ unten rechts auf jeder Seite des Portals (Platz `kundenportal.portal.assist`)
 * und die Einstellungen des Teams in den Einstellungen des CRM (Platz `kundenportal.settings`).
 * Die Bausteine des Chats kommen aus `modules/ki/public`; der Server baut den Kontext
 * (`backend/context.py`). Das Portal kennt die KI nicht.
 */
export function register(): void {
  modules.register({
    id: 'kundenportal.ki',
    label: 'kundenportal.ki.label',
    description: 'kundenportal.ki.description',
    icon: 'Sparkles',
    href: '',
    order: 120,
    kind: 'system',
    extends: 'kundenportal',
    builtin: true,
    contributions: {
      'kundenportal.portal.assist': () => import('./PortalAssist.svelte'),
      'kundenportal.settings': () => import('./KiPortalSettings.svelte')
    },
    messages: { de, en }
  });
}
