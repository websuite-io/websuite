import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Uptime Kuma - eine Erweiterung des Servers (Server 0.1.3): die Monitore aus Uptime Kuma auf der
 * Seite „Gesundheit“ (das Modul zeigt sie, die Erweiterung liefert sie im Backend) und hier die
 * Verbindung mit Zuordnung je App (Platz `libreworkspace.settings`). Geschaltet in den
 * Einstellungen des Servers.
 */
export function register(): void {
  modules.register({
    id: 'libreworkspace.uptimekuma',
    label: 'Uptime Kuma',
    description: 'libreworkspace.uptimekuma.description',
    icon: 'Timer',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'libreworkspace',
    builtin: true,
    contributions: {
      'libreworkspace.settings': () => import('./KumaSettings.svelte')
    },
    messages: { de, en }
  });
}
