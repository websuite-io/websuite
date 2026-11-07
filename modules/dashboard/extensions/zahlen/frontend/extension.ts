import { modules } from '#core/shell/registry.svelte.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { CHART_DAYS, CHART_FORMS, KPI_DAYS } from './zahlen';
import { kindLabel, kindOptions } from './kinds.svelte';
import { de, en } from './messages';

/**
 * Kennzahlen und Aktivität - eine Erweiterung des Dashboards (Dashboard 1.0): Kennzahl, Verlauf und
 * Aktivität mit **echten** Werten aus dem Ereignisspeicher (`/api/dashboard/zahlen`). Gezählt wird,
 * was die Module melden; das Dashboard kennt keins davon. Die erfundenen Zahlen bleiben in
 * `dashboard.beispiele` (Demo).
 */
const days = (values: readonly string[]) => values.map((value) => ({ value, label: `dashboard.zahlen.days.${value}` }));
const titled = (config: Record<string, unknown>) => {
  const key = kindLabel(config.kind);
  return key ? t(key) : undefined;
};

export function register(): void {
  modules.register({
    id: 'dashboard.zahlen',
    label: 'Kennzahlen und Aktivität',
    description: 'dashboard.zahlen.description',
    icon: 'ChartColumn',
    href: '',
    order: 100,
    kind: 'system',
    extends: 'dashboard',
    builtin: true,
    widgets: [
      {
        type: 'dashboard.zahlen.kpi',
        title: 'dashboard.zahlen.kpi.title',
        label: titled,
        description: 'dashboard.zahlen.kpi.description',
        icon: 'ChartColumn',
        category: 'kpi',
        sizes: ['s', 'm'],
        minSize: { w: 2, h: 2 },
        load: () => import('./KpiWidget.svelte'),
        config: [
          { key: 'kind', label: 'dashboard.zahlen.kind', type: 'select', options: kindOptions },
          { key: 'days', label: 'dashboard.zahlen.days', type: 'select', options: days(KPI_DAYS) }
        ],
        configSchema: { kind: { type: 'string', max: 120 }, days: { type: 'string', options: [...KPI_DAYS] } },
        defaults: { kind: '', days: '7' }
      },
      {
        type: 'dashboard.zahlen.chart',
        title: 'dashboard.zahlen.chart.title',
        label: titled,
        description: 'dashboard.zahlen.chart.description',
        icon: 'ChartColumn',
        category: 'chart',
        sizes: ['m', 'l'],
        minSize: { w: 4, h: 3 },
        load: () => import('./ChartWidget.svelte'),
        config: [
          { key: 'kind', label: 'dashboard.zahlen.kind', type: 'select', options: kindOptions },
          { key: 'days', label: 'dashboard.zahlen.days', type: 'select', options: days(CHART_DAYS) },
          {
            key: 'form',
            label: 'dashboard.zahlen.form',
            type: 'select',
            options: CHART_FORMS.map((value) => ({ value, label: `dashboard.zahlen.form.${value}` }))
          }
        ],
        configSchema: {
          kind: { type: 'string', max: 120 },
          days: { type: 'string', options: [...CHART_DAYS] },
          form: { type: 'string', options: [...CHART_FORMS] }
        },
        defaults: { kind: '', days: '30', form: 'area' }
      },
      {
        type: 'dashboard.zahlen.activity',
        title: 'dashboard.zahlen.activity.title',
        description: 'dashboard.zahlen.activity.description',
        icon: 'MessageSquare',
        category: 'info',
        sizes: ['m', 's'],
        load: () => import('./ActivityWidget.svelte'),
        multiple: false
      }
    ],
    messages: { de, en }
  });
}
