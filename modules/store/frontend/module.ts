import { modules } from '#core/shell/registry.svelte.ts';
import { modulstackSource } from './lib/source';
import { de, en } from './messages';

/**
 * Der Store meldet sich an - als App mit einer eigenen Quelle: dem Katalog von
 * modulstack.app (Module; ihre Erweiterungen bringen sie mit). Weitere Quellen bringen andere Module
 * mit (`storeSources`), etwa libreworkspace die Apps des Servers.
 */
export function register(): void {
  modules.register({
    id: 'store',
    label: 'Store',
    description: 'store.description',
    icon: 'Package',
    href: '/store',
    // Community-Quellen und ZIP hochladen (Store 0.2).
    settingsHref: '/store/einstellungen',
    help: {
      '/store': 'module/store/hilfe/',
      '/store/einstellungen': 'module/store/hilfe/#community-quellen'
    },
    order: 90,
    builtin: true,
    // Im App-Umschalter als „+“ am Ende.
    appStore: true,
    storeSources: [modulstackSource],
    // Updates der Module unter Einstellungen → Updates (Einzel-Updates, Core 1.3.2).
    contributions: {
      'updates.packages': () => import('./components/ModuleUpdates.svelte')
    },
    messages: { de, en }
  });
}
