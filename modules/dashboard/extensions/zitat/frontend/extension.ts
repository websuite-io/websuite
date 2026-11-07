import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';

/**
 * Zitat des Tages - eine Erweiterung des Dashboards.
 *
 * Sie meldet sich an wie ein Modul, nur als `dashboard.zitat` und unsichtbar
 * (`kind: 'system'`, `extends`). Ihr Widget gilt nur, solange sie und das
 * Dashboard eingeschaltet sind.
 */
export function register(): void {
  modules.register({
    id: 'dashboard.zitat',
    label: 'Zitat des Tages',
    description: 'dashboard.zitat.description',
    icon: 'MessageSquare',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.zitat.heute',
        title: 'dashboard.zitat.label',
        description: 'dashboard.zitat.widget.description',
        icon: 'MessageSquare',
        category: 'info',
        sizes: ['s', 'm'],
        load: () => import('./ZitatWidget.svelte'),
        multiple: false
      }
    ],
    messages: { de, en }
  });
}
