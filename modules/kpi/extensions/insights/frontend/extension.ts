import { modules } from '#core/shell/registry.svelte.ts';
import type { WidgetDefinition } from '#core/shell/widgets.ts';
import { de, en } from './messages';
import { chartOptions, chartTitle, insightsGroups } from './catalog.svelte';

type Config = { chart?: string; dashboard?: string; filters?: string };

/** Was beide Widgets teilen - in YAML (Dashboard 0.3): `type: kpi.insights.chart`, `chart: <Name>`. */
const schema: WidgetDefinition<Config>['configSchema'] = {
  chart: { type: 'string', max: 140 },
  dashboard: { type: 'string', max: 140 },
  filters: { type: 'string', max: 2000 }
};

/**
 * Frappe Insights - eine Erweiterung von `kpi`, unsichtbar (`kind: 'system'`, `extends`). Sie bringt
 * die Seite `/kpi/insights` (alle freigegebenen Diagramme, je Dashboard eine Seite) mit Einträgen in
 * der Seitenleiste von KPI, die Widgets „Insights-Diagramm“ und „Insights-Kennzahl“ und ihren
 * Abschnitt auf der Einstellungsseite von KPI (`kpi.settings`). Ist sie aus, zeigt die Registry
 * nichts davon und die Hülle sperrt ihre Seiten.
 */
export function register(): void {
  modules.register({
    id: 'kpi.insights',
    label: 'kpi.insights.label',
    description: 'kpi.insights.description',
    icon: 'ChartColumn',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'kpi',
    builtin: true,
    pages: ['/kpi/insights'],
    sideGroups: { kpi: insightsGroups },
    contributions: {
      'kpi.settings': () => import('./InsightsSettings.svelte')
    },
    widgets: [
      {
        type: 'kpi.insights.chart',
        title: 'kpi.insights.widget.chart',
        description: 'kpi.insights.widget.chartHint',
        icon: 'ChartColumn',
        category: 'chart',
        sizes: ['m', 'l'],
        load: () => import('./InsightsWidget.svelte'),
        href: '/kpi/insights',
        label: (config) => chartTitle(config.chart),
        config: [
          { key: 'chart', label: 'kpi.insights.widget.field.chart', type: 'select', options: () => chartOptions('chart') },
          { key: 'dashboard', label: 'kpi.insights.widget.field.dashboard', type: 'text' }
        ],
        configSchema: schema,
        defaults: { chart: '', dashboard: '', filters: '' }
      },
      {
        type: 'kpi.insights.number',
        title: 'kpi.insights.widget.number',
        description: 'kpi.insights.widget.numberHint',
        icon: 'ChartColumn',
        category: 'kpi',
        sizes: ['s', 'm'],
        load: () => import('./InsightsWidget.svelte'),
        href: '/kpi/insights',
        label: (config) => chartTitle(config.chart),
        config: [{ key: 'chart', label: 'kpi.insights.widget.field.number', type: 'select', options: () => chartOptions('number') }],
        configSchema: schema,
        defaults: { chart: '', dashboard: '', filters: '' }
      }
    ] as WidgetDefinition[],
    messages: { de, en }
  });
}
