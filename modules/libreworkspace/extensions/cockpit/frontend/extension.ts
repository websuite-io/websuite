import { SquareTerminal } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Cockpit - eine Erweiterung des Servers (Server 0.1.5): die Seite „Terminal“ (`/libreworkspace/terminal`)
 * mit den Sprüngen nach Cockpit, „In Cockpit öffnen“ an den Abschnitten der Seite „Gesundheit“
 * (Platz `libreworkspace.health.cockpit`) und die Adresse in den Einstellungen des Servers
 * (`libreworkspace.settings`). Cockpit öffnet im eigenen Tab - eingebettet wird nichts.
 */
export function register(): void {
  modules.register({
    id: 'libreworkspace.cockpit',
    label: 'Cockpit',
    description: 'libreworkspace.cockpit.description',
    icon: 'Server',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'libreworkspace',
    builtin: true,
    pages: ['/libreworkspace/terminal'],
    sideGroups: {
      libreworkspace: () => [
        { label: t('libreworkspace.nav.system'), items: [{ id: 'terminal', label: t('libreworkspace.cockpit.page'), href: '/libreworkspace/terminal', icon: SquareTerminal }] }
      ]
    },
    contributions: {
      'libreworkspace.settings': () => import('./CockpitSettings.svelte'),
      'libreworkspace.health.cockpit': () => import('./CockpitLink.svelte')
    },
    messages: { de, en }
  });
}
