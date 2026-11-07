import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Vaultwarden - eine Erweiterung von Zugänge: Sends erstellt Vaultwarden, die WebSuite öffnet sie.
 *
 * Meldet sich als `zugaenge.vaultwarden` an, unsichtbar (`kind: 'system'`, `extends`), und füllt
 * die Plätze `zugaenge.share` (Neues Send) und `zugaenge.settings` (welche Verbindung).
 */
export function register(): void {
  modules.register({
    id: 'zugaenge.vaultwarden',
    label: 'Vaultwarden',
    description: 'zugaenge.vaultwarden.description',
    icon: 'KeyRound',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'zugaenge',
    builtin: true,
    contributions: {
      'zugaenge.share': () => import('./VaultwardenShare.svelte'),
      'zugaenge.settings': () => import('./VaultwardenSettings.svelte')
    },
    messages: { de, en }
  });
}
