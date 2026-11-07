import { modules } from '#core/shell/registry.svelte.ts';
import { ICON_NAMES } from '#core/shell/registry.ts';
import type { WidgetSchemaField } from '#core/shell/widgets.ts';
import { de, en } from './messages';

/**
 * Dienste, Wetter und Neuigkeiten - eine Erweiterung des Dashboards mit den Widgets `monitor`,
 * `weather` und `rss` aus Glance. Die Daten holt immer der Server (`/api/dashboard/web/…`), nie
 * der Browser: keine Anfragen an fremde Seiten aus der Seite heraus.
 */
/** Ein Eintrag mit Adresse - in Dateien (Dashboard als YAML) wie im Dialog. */
const site = (extra: Record<string, WidgetSchemaField> = {}): WidgetSchemaField => ({
  type: 'object',
  fields: { title: { type: 'string', max: 80 }, url: { type: 'url' }, ...extra }
});

export function register(): void {
  modules.register({
    id: 'dashboard.web',
    label: 'Dienste, Wetter und Neuigkeiten',
    description: 'dashboard.web.description',
    icon: 'Globe',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.web.monitor',
        title: 'dashboard.web.monitor.title',
        description: 'dashboard.web.monitor.description',
        icon: 'Server',
        category: 'monitoring',
        sizes: ['s', 'm'],
        minSize: { w: 3, h: 2 },
        load: () => import('./MonitorWidget.svelte'),
        // `private` darf mit, wirkt aber nur für Administratoren - der Server prüft es.
        configSchema: {
          sites: { type: 'list', max: 20, of: site({ icon: { type: 'string', options: [...ICON_NAMES] } }) },
          private: { type: 'boolean' }
        },
        defaults: { sites: [], private: false }
      },
      {
        type: 'dashboard.web.weather',
        title: 'dashboard.web.weather.title',
        description: 'dashboard.web.weather.description',
        icon: 'Cloud',
        category: 'info',
        sizes: ['m', 's'],
        minSize: { w: 3, h: 2 },
        load: () => import('./WeatherWidget.svelte'),
        config: [
          { key: 'location', label: 'dashboard.web.weather.place', type: 'text', placeholder: 'dashboard.web.weather.placePlaceholder' },
          {
            key: 'units',
            label: 'dashboard.web.weather.units',
            type: 'select',
            options: [
              { value: 'metric', label: 'dashboard.web.weather.units.metric' },
              { value: 'imperial', label: 'dashboard.web.weather.units.imperial' }
            ]
          }
        ],
        configSchema: {
          location: { type: 'string', max: 100 },
          units: { type: 'string', options: ['metric', 'imperial'] }
        },
        defaults: { location: '', units: 'metric' }
      },
      {
        type: 'dashboard.web.rss',
        title: 'dashboard.web.rss.title',
        description: 'dashboard.web.rss.description',
        icon: 'FileText',
        category: 'info',
        sizes: ['m', 's', 'l'],
        minSize: { w: 3, h: 2 },
        load: () => import('./RssWidget.svelte'),
        config: [{ key: 'limit', label: 'dashboard.web.rss.limit', type: 'number', min: 1, max: 50 }],
        configSchema: {
          feeds: { type: 'list', max: 10, of: site() },
          limit: { type: 'number', min: 1, max: 50 }
        },
        defaults: { feeds: [], limit: 10 }
      }
    ],
    messages: { de, en }
  });
}
