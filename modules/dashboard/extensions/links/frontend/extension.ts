import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import type { BookmarksConfig } from './bookmarks';

/**
 * Lesezeichen - eine Erweiterung des Dashboards: Gruppen von Links in Spalten, wie `bookmarks`
 * in Glance. Nur Oberfläche - die Links stehen in den Einstellungen des Widgets.
 */
export function register(): void {
  modules.register({
    id: 'dashboard.links',
    label: 'Lesezeichen',
    description: 'dashboard.links.description',
    icon: 'Link',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.links.bookmarks',
        title: 'dashboard.links.bookmarks.title',
        description: 'dashboard.links.bookmarks.description',
        icon: 'Link',
        category: 'apps',
        sizes: ['m', 'l'],
        minSize: { w: 3, h: 2 },
        load: () => import('./BookmarksWidget.svelte'),
        configSchema: {
          groups: {
            type: 'list',
            max: 50,
            of: {
              type: 'object',
              fields: {
                title: { type: 'string', max: 80 },
                links: { type: 'list', max: 100, of: { type: 'object', fields: { title: { type: 'string', max: 80 }, url: { type: 'url' } } } }
              }
            }
          }
        },
        defaults: { groups: [] } as BookmarksConfig
      }
    ],
    messages: { de, en }
  });
}
