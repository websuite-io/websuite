<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { toast } from 'svelte-sonner';
  import { ChartColumn, Download, ExternalLink } from '@lucide/svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { requireUser } from '#core/auth/auth.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { csvHref, loadChartData, loadCharts, loadDashboards, type ChartData, type InsightsChart, type InsightsDashboard } from './api';
  import ChartView from './InsightsChart.svelte';

  /**
   * Frappe Insights in KPI: die freigegebenen Diagramme (`/kpi/insights`) oder die eines Dashboards
   * (`/kpi/insights/<Dashboard>`), gezeichnet von der WebSuite; je Diagramm „In Insights öffnen“ und
   * die CSV-Datei (mit dem Recht „Daten exportieren“).
   */
  let charts = $state<InsightsChart[] | null>(null);
  let dashboards = $state<InsightsDashboard[]>([]);
  let home = $state('');
  let canExport = $state(false);
  let failed = $state('');
  let data = $state<Record<string, ChartData | string>>({});

  const current = $derived(page.params.dashboard ?? '');
  const dashboard = $derived(dashboards.find((d) => d.name === current));
  const shown = $derived((charts ?? []).filter((c) => !current || dashboard?.charts.includes(c.name)));
  const title = $derived(dashboard?.title ?? t('kpi.insights.nav.all'));
  const external = $derived(safeWebUrl(dashboard ? dashboard.url : home));

  onMount(async () => {
    await requireUser();
    try {
      const [c, d] = await Promise.all([loadCharts(), loadDashboards()]);
      charts = c.charts;
      dashboards = d.dashboards;
      home = c.insights_url;
      canExport = c.can_export;
    } catch (e) {
      failed = (e as Error).message;
      toast.error(failed);
    }
  });

  $effect(() => {
    const dash = current;
    for (const chart of shown) {
      const key = `${dash}|${chart.name}`;
      if (key in data) continue;
      data[key] = '';
      loadChartData(chart.name, dash)
        .then((found) => (data[key] = found))
        .catch((e) => (data[key] = (e as Error).message));
    }
  });
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-2">
      <h1 class="text-2xl font-bold tracking-tight">{title}</h1>
      {#if external}
        <Button variant="outline" href={external} target="_blank" rel="noopener noreferrer">
          <ExternalLink size={16} class="mr-1" />{t('kpi.insights.open')}
        </Button>
      {/if}
    </div>

    {#if failed}
      <p class="text-sm text-destructive">{failed}</p>
    {:else if charts === null}
      <Skeleton class="h-64 w-full" />
    {:else if !shown.length}
      <div class="flex flex-col items-start gap-2 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
        <ChartColumn class="size-6" />
        {t('kpi.insights.page.empty')}
      </div>
    {:else}
      <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {#each shown as chart (chart.name)}
          {@const found = data[`${current}|${chart.name}`]}
          {@const link = safeWebUrl(chart.url)}
          <section class="min-w-0 space-y-4 rounded-lg border bg-card p-4 sm:p-5 {chart.chart_type === 'Table' ? 'lg:col-span-2' : ''}">
            <div class="flex items-center justify-between gap-2">
              <h2 class="truncate text-sm font-medium">{chart.title}</h2>
              <div class="flex shrink-0 gap-2">
                {#if canExport && chart.supported && chart.chart_type !== 'Number'}
                  <Hint text={t('kpi.insights.csv')}>
                    <Button variant="ghost" size="icon-sm" href={csvHref(chart.name, current)} download aria-label={t('kpi.insights.csv')}>
                      <Download size={16} />
                    </Button>
                  </Hint>
                {/if}
                {#if link}
                  <Hint text={t('kpi.insights.open')}>
                    <Button variant="ghost" size="icon-sm" href={link} target="_blank" rel="noopener noreferrer" aria-label={t('kpi.insights.open')}>
                      <ExternalLink size={16} />
                    </Button>
                  </Hint>
                {/if}
              </div>
            </div>
            {#if typeof found === 'object' && found}
              <ChartView data={found} />
            {:else if found}
              <p class="text-sm text-destructive">{found}</p>
            {:else}
              <Skeleton class="h-48 w-full" />
            {/if}
          </section>
        {/each}
      </div>
    {/if}
  </div>
</PageShell>
