import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Wazuh - eine Erweiterung des Servers (Server 0.1.5, Stufe 4): Alarme, Agent und Dateiintegrität
 * aus Wazuh auf einem anderen Server im Abschnitt „Sicherheit“ der Gesundheit
 * (`libreworkspace.health.security`), Einstellung in den Einstellungen des Servers
 * (`libreworkspace.settings`). Die Zugänge sind Verbindungen des Core (Arten `wazuh`, `wazuh_indexer`).
 */
export function register(): void {
  modules.register({
    id: 'libreworkspace.wazuh',
    label: 'Wazuh',
    description: 'libreworkspace.wazuh.description',
    icon: 'Server',
    href: '',
    order: 120,
    kind: 'system',
    extends: 'libreworkspace',
    builtin: true,
    contributions: {
      'libreworkspace.health.security': () => import('./WazuhCard.svelte'),
      'libreworkspace.settings': () => import('./WazuhSettings.svelte')
    },
    messages: { de, en }
  });
}
