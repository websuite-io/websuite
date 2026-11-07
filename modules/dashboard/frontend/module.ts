import { modules } from '#core/shell/registry.svelte.ts';
import { systemApps } from '#core/shell/systemApps.svelte.ts';
import type { WidgetDefinition } from '#core/shell/widgets.ts';
import { ICON_NAMES } from '#core/shell/registry.ts';
import { de, en } from './messages';
import { t } from '#core/i18n/i18n.svelte.ts';

/**
 * Das Dashboard meldet sich an - als **System-Modul**: keine App im App-Menü,
 * sondern die Startseite im Steckplatz `home` (`/dashboard`).
 *
 * Es bringt die allgemeinen Widgets mit. Fachliche Widgets (fällige Übungen,
 * Leads) melden die Module selbst an, in ihrem eigenen `register()` - das
 * Dashboard kennt sie nicht und zeigt sie trotzdem. Jede Komponente wird erst
 * geladen, wenn das Widget auf einer Seite steht.
 *
 * Was nicht jeder braucht, sind Erweiterungen (`extensions/`): die Beispiel-Widgets mit
 * erfundenen Zahlen (`dashboard.beispiele`), die Serverüberwachung (`dashboard.system`) und das
 * Zitat des Tages. `WIDGET_MOVES` zieht gespeicherte Widgets auf ihre neuen Kennungen um.
 */
const WIDGETS: WidgetDefinition[] = [
  {
    type: 'dashboard.app',
    title: 'dashboard.w.app.title',
    label: (config) => modules.all.find((m) => m.id === config.app)?.label ?? systemApps.find(config.app)?.label,
    description: 'dashboard.w.app.description',
    icon: 'Package',
    category: 'apps',
    sizes: ['s', 'm'],
    minSize: { w: 2, h: 1 },
    frame: 'bare',
    load: () => import('./widgets/AppWidget.svelte'),
    config: [
      {
        key: 'app',
        label: 'dashboard.w.app.title',
        type: 'select',
        options: () => [
          ...modules.all.map((m) => ({ value: m.id, label: m.label })),
          ...systemApps.ensure().map((a) => ({ value: a.id, label: a.label }))
        ]
      }
    ],
    // Im Katalog steht jede App für sich: „App: Skripte“, „App: CRM“.
    // Die Apps des Systems (Nextcloud, Bitwarden …) stehen daneben, in derselben Kachel.
    variants: () => [
      ...modules.all.map((m) => ({
        key: m.id,
        title: t('dashboard.w.app.variant', { name: m.label }),
        description: m.description,
        icon: m.icon,
        config: { app: m.id }
      })),
      ...systemApps.ensure().map((a) => ({
        key: a.id,
        title: t('dashboard.w.app.variant', { name: a.label }),
        description: a.description,
        icon: a.icon,
        config: { app: a.id }
      }))
    ]
  },
  {
    // Alle Apps des Systems auf einmal - auch die Server-Apps von Libre Workspace.
    type: 'dashboard.apps',
    title: 'dashboard.w.apps.title',
    description: 'dashboard.w.apps.description',
    icon: 'Globe',
    category: 'apps',
    sizes: ['m', 'l'],
    load: () => import('./widgets/AppsWidget.svelte'),
    multiple: false
  },
  {
    type: 'dashboard.link',
    title: 'dashboard.w.link.title',
    label: (config) => (typeof config.title === 'string' && config.title) || undefined,
    description: 'dashboard.w.link.description',
    icon: 'Link',
    category: 'apps',
    sizes: ['s'],
    minSize: { w: 2, h: 1 },
    frame: 'bare',
    load: () => import('./widgets/LinkWidget.svelte'),
    config: [
      { key: 'url', label: 'dashboard.w.link.url', type: 'text', placeholder: 'dashboard.w.link.urlPlaceholder' },
      { key: 'description', label: 'dashboard.w.link.text', type: 'text' },
      {
        key: 'icon',
        label: 'dashboard.w.link.icon',
        type: 'select',
        options: () => ICON_NAMES.map((name) => ({ value: name, label: name }))
      }
    ],
    configSchema: {
      url: { type: 'url' },
      description: { type: 'string', max: 200 },
      icon: { type: 'string', options: [...ICON_NAMES] }
    },
    defaults: { url: '', description: '', icon: 'Link' }
  },
  {
    type: 'dashboard.clock',
    title: 'dashboard.w.clock.title',
    description: 'dashboard.w.clock.description',
    icon: 'Clock',
    category: 'info',
    sizes: ['s', 'm'],
    configSchema: { timezones: { type: 'list', max: 8, of: { type: 'object', fields: { timezone: { type: 'string', max: 64 }, label: { type: 'string', max: 40 } } } } },
    load: () => import('./widgets/ClockWidget.svelte'),
    multiple: false
  },
  {
    type: 'dashboard.tasks',
    title: 'dashboard.w.tasks.title',
    description: 'dashboard.w.tasks.description',
    icon: 'ListChecks',
    category: 'info',
    sizes: ['m', 's'],
    minSize: { w: 3, h: 2 },
    load: () => import('./widgets/TasksWidget.svelte'),
    // Die Liste ist der Inhalt - sie kommt mit in die Datei (Dashboard als YAML).
    configSchema: {
      tasks: {
        type: 'list',
        max: 200,
        of: { type: 'object', fields: { id: { type: 'string', max: 64 }, text: { type: 'string', max: 500 }, done: { type: 'boolean' } } }
      }
    },
    defaults: { tasks: [] }
  },
  {
    type: 'dashboard.actions',
    title: 'dashboard.w.actions.title',
    description: 'dashboard.w.actions.description',
    icon: 'Wrench',
    category: 'action',
    sizes: ['m', 's'],
    load: () => import('./widgets/ActionsWidget.svelte'),
    multiple: false
  }
];

/** Seit 21.10.2026 in Erweiterungen - gespeicherte Dashboards behalten ihre Widgets. */
const WIDGET_MOVES = [
  { from: 'dashboard.kpi', to: 'dashboard.beispiele.kpi' },
  { from: 'dashboard.chart', to: 'dashboard.beispiele.chart' },
  { from: 'dashboard.activity', to: 'dashboard.beispiele.activity' },
  { from: 'dashboard.server', to: 'dashboard.system.server' },
  { from: 'dashboard.services', to: 'dashboard.system.services' }
];

export function register(): void {
  modules.register({
    id: 'dashboard',
    label: 'Dashboard',
    icon: 'ChartColumn',
    href: '',
    order: 0,
    kind: 'system',
    builtin: true,
    slots: { home: () => import('./pages/DashboardHome.svelte') },
    widgets: WIDGETS,
    widgetMoves: WIDGET_MOVES,
    // Vorlagen für Seiten (0.4) - eigene Zeilen in der Sicherung.
    backupLabels: { dashboard_templates: 'dashboard.templates.table' },
    // Das „?“ in der Kopfzeile führt zur Anleitung (Doku „So geht's“).
    help: { '/dashboard': 'module/dashboard/hilfe/' },
    messages: { de, en }
  });
}
