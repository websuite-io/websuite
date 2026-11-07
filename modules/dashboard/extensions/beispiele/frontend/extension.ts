import { modules } from '#core/shell/registry.svelte.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { KPI_METRICS, type KpiMetric } from './sample';
import { de, en } from './messages';

/**
 * Beispiel-Widgets - eine Erweiterung des Dashboards. Kennzahl, Verlauf und Aktivität mit
 * erfundenen Zahlen (`sample: true`, der Rahmen schreibt es dazu), zum Ausprobieren, bis die
 * Module echte Werte liefern. Wer sie nicht will, schaltet sie unter Einstellungen → Module ab.
 */
export function register(): void {
  modules.register({
    id: 'dashboard.beispiele',
    label: 'Beispiel-Widgets',
    description: 'dashboard.beispiele.description',
    icon: 'ChartColumn',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.beispiele.kpi',
        title: 'dashboard.beispiele.kpi.title',
        label: (config) => {
          const key = KPI_METRICS[config.metric as KpiMetric]?.label;
          return key ? t(key) : undefined;
        },
        description: 'dashboard.beispiele.kpi.description',
        icon: 'ChartColumn',
        category: 'kpi',
        sizes: ['s', 'm'],
        minSize: { w: 2, h: 2 },
        load: () => import('./KpiWidget.svelte'),
        config: [
          {
            key: 'metric',
            label: 'dashboard.beispiele.kpi.title',
            type: 'select',
            options: [
              { value: 'revenue', label: 'dashboard.beispiele.metric.revenue' },
              { value: 'users', label: 'dashboard.beispiele.metric.users' },
              { value: 'visitors', label: 'dashboard.beispiele.metric.visitors' },
              { value: 'load', label: 'dashboard.beispiele.metric.load' }
            ]
          }
        ],
        defaults: { metric: 'revenue' },
        sample: true
      },
      {
        type: 'dashboard.beispiele.chart',
        title: 'dashboard.beispiele.chart.title',
        label: (config) => {
          const key = (
            {
              area: 'dashboard.beispiele.chart.title',
              line: 'dashboard.beispiele.chart.title',
              bar: 'dashboard.beispiele.chart.compare',
              pie: 'dashboard.beispiele.chart.share'
            } as Record<string, string>
          )[String(config.kind)];
          return key ? t(key) : undefined;
        },
        description: 'dashboard.beispiele.chart.description',
        icon: 'ChartColumn',
        category: 'chart',
        sizes: ['m', 'l'],
        minSize: { w: 4, h: 3 },
        load: () => import('./ChartWidget.svelte'),
        config: [
          {
            key: 'kind',
            label: 'dashboard.beispiele.chart.kind',
            type: 'select',
            options: [
              { value: 'area', label: 'dashboard.beispiele.chart.area' },
              { value: 'line', label: 'dashboard.beispiele.chart.line' },
              { value: 'bar', label: 'dashboard.beispiele.chart.bar' },
              { value: 'pie', label: 'dashboard.beispiele.chart.pie' }
            ]
          }
        ],
        defaults: { kind: 'area' },
        sample: true
      },
      {
        type: 'dashboard.beispiele.activity',
        title: 'dashboard.beispiele.activity.title',
        description: 'dashboard.beispiele.activity.description',
        icon: 'MessageSquare',
        category: 'info',
        sizes: ['m', 's'],
        load: () => import('./ActivityWidget.svelte'),
        sample: true
      }
    ],
    messages: { de, en }
  });
}
