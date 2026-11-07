import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { calendarOptions } from './calendars.svelte';
import type { CalendarConfig } from './month';

/**
 * Kalender - eine Erweiterung des Dashboards: der Monat mit heute, wie `calendar` in Glance, auf
 * Wunsch mit den Terminen eines Kalenders aus Nextcloud (CalDAV, über den Server).
 */
export function register(): void {
  modules.register({
    id: 'dashboard.calendar',
    label: 'Kalender',
    description: 'dashboard.calendar.description',
    icon: 'Calendar',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    contributions: {
      // Welche davon alle Konten sehen - unter Einstellungen → Verbindungen, bei der Verbindung
      // `nextcloud` (nur Administratoren; das Dashboard hat keine eigene Einstellungsseite).
      'core.settings.connections': () => import('./CalendarSharing.svelte')
    },
    widgets: [
      {
        type: 'dashboard.calendar.month',
        title: 'dashboard.calendar.month.title',
        description: 'dashboard.calendar.month.description',
        icon: 'Calendar',
        category: 'info',
        sizes: ['s', 'm'],
        minSize: { w: 3, h: 3 },
        load: () => import('./CalendarWidget.svelte'),
        config: [{ key: 'calendar', label: 'dashboard.calendar.source', type: 'select', options: calendarOptions }],
        configSchema: { calendar: { type: 'string', max: 500 } },
        defaults: { calendar: 'none' } satisfies CalendarConfig
      }
    ],
    messages: { de, en }
  });
}
