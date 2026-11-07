import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Demo meldet sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Der Hinweis „Demo“ steht in der Kopfzeile (`header-start`), die Zugänge unter der Anmeldekarte
 * (`login`). Erweiterungen tragen über den Platz `demo.settings` (Einstellungen) bei; geschaltet werden sie auf der Einstellungsseite (`settingsHref`).
 */
export function register(): void {
  modules.register({
    id: 'demo',
    label: 'demo.title',
    description: 'demo.description',
    icon: 'Sparkles',
    href: '/demo',
    settingsHref: '/demo/einstellungen',
    help: {
      '/demo': 'module/demo/hilfe/',
      '/demo/einstellungen': 'module/demo/hilfe/#einstellungen'
    },
    order: 100,
    builtin: true,
    slots: {
      'header-start': () => import('./components/DemoBanner.svelte'),
      login: () => import('./components/LoginAccounts.svelte')
    },
    messages: { de, en }
  });
}
