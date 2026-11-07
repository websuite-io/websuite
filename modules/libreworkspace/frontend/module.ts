import { modules } from '#core/shell/registry.svelte.ts';
import { serverAppsSource } from './lib/storeSource';
import { de, en } from './messages';

/**
 * Libre Workspace meldet sich an - als App „Server“, das Gegenstück zu
 * `ready()` in `modules/libreworkspace/backend/apps.py`.
 *
 * Alles, was hier zu sehen ist, kommt von der Erweiterung auf dem Server von
 * Libre Workspace (`server/`), weitergereicht vom Backend dieses Moduls: Apps,
 * Zustand, Aufgaben, Auslastung, Kacheln - und unter „Verwaltung“ das
 * Admin-Portal aus WebSuite (`ws/`), übernommen mit seinen Komponenten.
 */
export function register(): void {
  modules.register({
    id: 'libreworkspace',
    label: 'Server',
    description: 'libreworkspace.description',
    icon: 'Server',
    href: '/libreworkspace',
    // Die Erweiterungen (Uptime Kuma) und ihre Einstellungen.
    settingsHref: '/libreworkspace/einstellungen',
    // Das „?“ oben rechts: die passende Stelle der Nutzer-Hilfe (`docs/module/libreworkspace/hilfe.md`).
    help: {
      '/libreworkspace': 'module/libreworkspace/hilfe/',
      '/libreworkspace/app/*': 'module/libreworkspace/hilfe/#apps-des-servers',
      '/libreworkspace/gesundheit': 'module/libreworkspace/hilfe/#gesundheit',
      '/libreworkspace/aufgaben': 'module/libreworkspace/hilfe/#aufgaben',
      '/libreworkspace/verwaltung': 'module/libreworkspace/hilfe/#verwaltung',
      '/libreworkspace/terminal': 'module/libreworkspace/hilfe/#terminal-und-cockpit',
      '/libreworkspace/protokoll': 'module/libreworkspace/hilfe/#protokoll',
      '/libreworkspace/einstellungen': 'module/libreworkspace/hilfe/#einstellungen-und-erweiterungen'
    },
    order: 40,
    builtin: true,
    children: [
      { label: 'libreworkspace.nav.apps', href: '/libreworkspace' },
      { label: 'libreworkspace.nav.health', href: '/libreworkspace/gesundheit' },
      { label: 'libreworkspace.nav.tasks', href: '/libreworkspace/aufgaben' },
      { label: 'libreworkspace.nav.admin', href: '/libreworkspace/verwaltung' }
    ],
    // Die Apps des Servers im Store - nur, solange dieses Modul an ist.
    storeSources: [serverAppsSource],
    messages: { de, en },
    // In der Einrichtung: mit oder ohne Libre Workspace, und wohin verbinden.
    setupSteps: [
      {
        id: 'libreworkspace.server',
        title: 'libreworkspace.setup.title',
        load: () => import('./setup/LibreWorkspaceStep.svelte')
      }
    ],
    // Aus dem WebSuite-Frontend: Apps und Aufgaben öffnen im Fenster, wenn ein
    // Desktop sie zeichnet - sonst als Seite (`ws/tasks.svelte.ts`).
    // Die Aufgaben des Servers stehen in der Glocke bei den Meldungen (ein Symbol statt zwei):
    // Statusmarke am Symbol, Liste im Menü - nur für Administratoren.
    contributions: {
      'core.notifications.status': () => import('./components/TasksStatus.svelte'),
      'core.notifications.panel': () => import('./components/TasksPanel.svelte')
    },
    windows: [
      {
        kind: 'libreworkspace.app',
        title: 'libreworkspace.window.app',
        icon: 'Server',
        size: { width: 1040, height: 660 },
        load: () => import('./windows/AppWindow.svelte')
      },
      {
        kind: 'libreworkspace.tasks',
        title: 'libreworkspace.nav.tasks',
        icon: 'ListChecks',
        size: { width: 760, height: 560 },
        load: () => import('./windows/TasksWindow.svelte')
      }
    ],
    // Die Kacheln der Apps gingen in die Apps des Core auf (`/api/apps`, Core 1.3): eine App
    // steht jetzt als „App“ des Dashboards da, alle als dessen Raster „Apps“.
    widgetMoves: [
      { from: 'libreworkspace.app', to: 'dashboard.app', config: (old) => ({ app: `libreworkspace.${old.app}` }) },
      { from: 'libreworkspace.apps', to: 'dashboard.apps' }
    ],
    widgets: [
      {
        type: 'libreworkspace.health',
        title: 'libreworkspace.widget.health',
        description: 'libreworkspace.widget.health.hint',
        icon: 'Server',
        category: 'monitoring',
        sizes: ['s', 'm'],
        load: () => import('./widgets/HealthWidget.svelte'),
        multiple: false
      },
      {
        type: 'libreworkspace.server',
        title: 'libreworkspace.widget.server',
        description: 'libreworkspace.widget.server.hint',
        icon: 'Server',
        category: 'monitoring',
        sizes: ['s', 'm'],
        load: () => import('./widgets/ServerWidget.svelte'),
        multiple: false
      },
      {
        // Server 0.1.5: SMART, RAID, LVM - der Punkt in der Kopfzeile warnt bei einer auffälligen Platte.
        type: 'libreworkspace.disks',
        title: 'libreworkspace.widget.disks',
        description: 'libreworkspace.widget.disks.hint',
        icon: 'Database',
        category: 'monitoring',
        sizes: ['s', 'm'],
        load: () => import('./widgets/DisksWidget.svelte'),
        href: '/libreworkspace/gesundheit',
        requires: 'staff',
        multiple: false
      },
      {
        type: 'libreworkspace.tasks',
        title: 'libreworkspace.widget.tasks',
        description: 'libreworkspace.widget.tasks.hint',
        icon: 'ListChecks',
        category: 'monitoring',
        sizes: ['s', 'm'],
        load: () => import('./widgets/TasksWidget.svelte'),
        href: '/libreworkspace/aufgaben',
        requires: 'staff',
        multiple: false
      }
    ]
  });
}
