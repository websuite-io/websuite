import { ChartColumn, ExternalLink, LayoutDashboard } from '@lucide/svelte';
import type { SideGroup } from '#core/shell/sideList.ts';
import type { WidgetOption } from '#core/shell/widgets.ts';
import { safeWebUrl } from '#core/design/safeHref.ts';
import { t } from '#core/i18n/i18n.svelte.ts';
import { loadCharts, loadDashboards, type InsightsChart, type InsightsDashboard } from './api';

/**
 * Was freigegeben ist - für die Seitenleiste von KPI (`sideGroups`) und die Auswahl der Widgets.
 * Wie `nocodbGroups`: gibt zurück, was da ist, und lädt beim ersten Mal im Hintergrund.
 */
let charts = $state<InsightsChart[] | null>(null);
let dashboards = $state<InsightsDashboard[]>([]);
let home = $state('');
let pending = false;

function ensure(): void {
  if (charts !== null || pending || typeof window === 'undefined') return;
  pending = true;
  void Promise.all([loadCharts(), loadDashboards()])
    .then(([c, d]) => {
      charts = c.charts;
      dashboards = d.dashboards;
      home = c.insights_url;
    })
    .catch(() => (charts = []))
    .finally(() => (pending = false));
}

export function insightsGroups(): SideGroup[] {
  ensure();
  if (!charts?.length) return [];
  const external = safeWebUrl(home);
  return [
    {
      label: t('kpi.insights.label'),
      items: [
        { id: 'insights', label: t('kpi.insights.nav.all'), href: '/kpi/insights', icon: ChartColumn, count: charts.length },
        ...dashboards.map((d) => ({
          id: `insights:${d.name}`,
          label: d.title,
          href: `/kpi/insights/${encodeURIComponent(d.name)}`,
          icon: LayoutDashboard
        })),
        ...(external ? [{ id: 'insights:open', label: t('kpi.insights.open'), href: external, icon: ExternalLink, external: true }] : [])
      ]
    }
  ];
}

/** Die Auswahl im Einstellungsdialog eines Widgets - Kennzahlen oder alles andere. */
export function chartOptions(kind: 'number' | 'chart'): WidgetOption[] {
  ensure();
  return (charts ?? [])
    .filter((c) => (kind === 'number' ? c.chart_type === 'Number' : c.chart_type !== 'Number'))
    .map((c) => ({ value: c.name, label: c.title }));
}

export function chartTitle(name: unknown): string | undefined {
  return charts?.find((c) => c.name === name)?.title;
}

/** Nach dem Freigeben neu laden. */
export function reloadCatalog(): void {
  charts = null;
}
