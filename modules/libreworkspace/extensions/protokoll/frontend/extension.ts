import { ScrollText } from '@lucide/svelte';
import { t } from '#core/i18n/i18n.svelte.ts';
import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Protokoll - eine Erweiterung des Servers (Server 0.1.5, Stufe 3): die Seite „Protokoll“
 * (`/libreworkspace/protokoll`) mit Anmeldungen, Befehlen und sudo-Sitzungen, nur lesend.
 * Eingerichtet wird auf dem Server mit `websuite-host protokoll`. Seit Stufe 4 dazu die Weitergabe an
 * einen anderen Server: Zustand im Abschnitt „Sicherheit“ der Gesundheit
 * (`libreworkspace.health.security`), Schwelle für den Alarm in den Einstellungen (`libreworkspace.settings`).
 */
export function register(): void {
  modules.register({
    id: 'libreworkspace.protokoll',
    label: 'libreworkspace.protokoll.title',
    description: 'libreworkspace.protokoll.description',
    icon: 'FileText',
    href: '',
    order: 110,
    kind: 'system',
    extends: 'libreworkspace',
    builtin: true,
    pages: ['/libreworkspace/protokoll'],
    sideGroups: {
      libreworkspace: () => [
        { label: t('libreworkspace.nav.system'), items: [{ id: 'protokoll', label: t('libreworkspace.protokoll.title'), href: '/libreworkspace/protokoll', icon: ScrollText }] }
      ]
    },
    contributions: {
      'libreworkspace.health.security': () => import('./ForwardingCard.svelte'),
      'libreworkspace.settings': () => import('./ForwardingSettings.svelte')
    },
    messages: { de, en }
  });
}
