import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Die Webseiten melden sich an - das Gegenstück zu `ready()` in `backend/apps.py`.
 *
 * Eine Seite für die Übersicht, eine je Webseite; dazu ein Widget fürs Dashboard. Die
 * Verbindungsart `wordpress` und die Aufgaben nach Zeitplan meldet das Backend an.
 */
export function register(): void {
  modules.register({
    id: 'webseiten',
    label: 'webseiten.module.label',
    description: 'webseiten.description',
    icon: 'Globe',
    href: '/webseiten',
    order: 27,
    builtin: true,
    help: {
      '/webseiten': 'module/webseiten/hilfe/',
      '/webseiten/seite/*': 'module/webseiten/hilfe/#eine-seite-im-detail'
    },
    widgets: [
      {
        type: 'webseiten.sites',
        title: 'webseiten.widget.title',
        description: 'webseiten.widget.description',
        icon: 'Globe',
        category: 'kpi',
        sizes: ['s', 'm'],
        load: () => import('./widgets/SitesWidget.svelte'),
        href: '/webseiten',
        multiple: false
      }
    ],
    backupLabels: {
      webseiten_sites: 'webseiten.backup.sites',
      webseiten_checks: 'webseiten.backup.checks',
      webseiten_days: 'webseiten.backup.days'
    },
    messages: { de, en }
  });
}
