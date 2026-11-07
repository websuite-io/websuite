import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Serverüberwachung - eine Erweiterung des Dashboards: die Widgets „Server“ und „Dienste“ für
 * Administratoren, mit den Werten aus `/api/dashboard/system`.
 */
export function register(): void {
  modules.register({
    id: 'dashboard.system',
    label: 'Serverüberwachung',
    description: 'dashboard.system.description',
    icon: 'Database',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.system.server',
        title: 'dashboard.system.server.title',
        description: 'dashboard.system.server.description',
        icon: 'Database',
        category: 'monitoring',
        sizes: ['m', 's'],
        minSize: { w: 3, h: 3 },
        load: () => import('./ServerWidget.svelte'),
        requires: 'staff',
        multiple: false
      },
      {
        type: 'dashboard.system.services',
        title: 'dashboard.system.services.title',
        description: 'dashboard.system.services.description',
        icon: 'ListChecks',
        category: 'monitoring',
        sizes: ['s', 'm'],
        load: () => import('./ServicesWidget.svelte'),
        requires: 'staff',
        multiple: false
      }
    ],
    messages: { de, en }
  });
}
