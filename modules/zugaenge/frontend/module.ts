import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Zugänge meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Den Tresor bringen Erweiterungen (Vaultwarden) über die Plätze `zugaenge.share` und
 * `zugaenge.settings` mit.
 */
export function register(): void {
  modules.register({
    id: 'zugaenge',
    label: 'zugaenge.module.label',
    description: 'zugaenge.description',
    icon: 'KeyRound',
    href: '/zugaenge',
    settingsHref: '/zugaenge/einstellungen',
    // Das „?“ oben rechts: die passende Stelle der Nutzer-Hilfe (`docs/module/zugaenge/hilfe.md`).
    help: {
      '/zugaenge': 'module/zugaenge/hilfe/',
      '/zugaenge/einstellungen': 'module/zugaenge/hilfe/#einrichten'
    },
    order: 85,
    builtin: true,
    messages: { de, en }
  });
}
