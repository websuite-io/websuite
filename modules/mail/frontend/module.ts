import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Mail meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Plätze für Erweiterungen: `mail.actions` (über dem Eingang), `mail.message` (neben einer
 * Unterhaltung, Props `messageId`, `thread`) und `mail.settings` (Einstellungen). Geschaltet werden
 * sie auf der Einstellungsseite (`settingsHref`).
 */
export function register(): void {
  modules.register({
    id: 'mail',
    label: 'mail.title',
    description: 'mail.description',
    icon: 'Mail',
    href: '/mail',
    settingsHref: '/mail/einstellungen',
    order: 35,
    builtin: true,
    help: {
      '/mail': 'module/mail/hilfe/',
      '/mail/thread/*': 'module/mail/hilfe/#eine-unterhaltung-lesen',
      '/mail/postfaecher': 'module/mail/hilfe/#postfächer-einrichten',
      '/mail/einstellungen': 'module/mail/hilfe/#einstellungen'
    },
    messages: { de, en }
  });
}
