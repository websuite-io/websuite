import { modules } from '#core/shell/registry.svelte.ts';
import { de, en } from './messages';
import { insights } from './insights.svelte';

/**
 * KPI meldet sich an: eine App mit den gespeicherten Auswertungen in der Seitenleiste und ein
 * Widget, das eine davon auf das Dashboard legt (optional - jede Auswertung hat ihre Seite).
 *
 * Plätze für Erweiterungen: `kpi.settings` (ein Abschnitt der Einstellungsseite) und Gruppen in der
 * Seitenleiste (`sideGroups: { kpi: … }`).
 */
export function register(): void {
  modules.register({
    id: 'kpi',
    label: 'KPI',
    description: 'kpi.description',
    icon: 'ChartColumn',
    href: '/kpi',
    order: 60,
    // Hier schaltet man die Erweiterungen (Frappe Insights) und stellt sie ein (Platz `kpi.settings`).
    settingsHref: '/kpi/einstellungen',
    // Nutzer-Hilfe (`docs/module/kpi/hilfe.md`); bei gleicher Länge gilt der erste Eintrag - `*` zuletzt.
    help: {
      '/kpi': 'module/kpi/hilfe/',
      '/kpi/neu': 'module/kpi/hilfe/#mit-einer-vorlage-beginnen',
      '/kpi/einstellungen': 'module/kpi/hilfe/#einrichten',
      '/kpi/insights': 'module/kpi/hilfe/#diagramme-aus-frappe-insights',
      '/kpi/*': 'module/kpi/hilfe/#was-die-arten-rechnen'
    },
    builtin: true,
    widgets: [
      {
        type: 'kpi.insight',
        title: 'kpi.widget.title',
        description: 'kpi.widget.description',
        icon: 'ChartColumn',
        category: 'kpi',
        sizes: ['m', 'l'],
        load: () => import('./widgets/InsightWidget.svelte'),
        href: (config) => (config.insight ? `/kpi/${config.insight}` : '/kpi'),
        label: (config) => insights.all.find((i) => i.id === config.insight)?.name,
        config: [
          {
            key: 'insight',
            label: 'kpi.widget.insight',
            type: 'select',
            options: () => insights.all.map((i) => ({ value: i.id, label: i.name }))
          }
        ],
        defaults: { insight: '' }
      }
    ],
    messages: { de, en }
  });
}
