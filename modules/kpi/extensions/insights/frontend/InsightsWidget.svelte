<script lang="ts">
  import { Download, ExternalLink } from '@lucide/svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { csvHref, loadChartData, type ChartData } from './api';
  import InsightsChart from './InsightsChart.svelte';

  /**
   * Ein Diagramm oder eine Kennzahl aus Insights auf dem Dashboard (`kpi.insights.chart`,
   * `kpi.insights.number`). Die Daten holt der Server mit der Verbindung `frappe` und hält sie 60 s;
   * wählbar ist nur, was ein Administrator freigegeben hat.
   */
  let { config, editing, report }: WidgetProps<{ chart?: string; dashboard?: string; filters?: string }> = $props();

  let data = $state<ChartData | null>(null);
  let error = $state('');

  $effect(() => {
    const name = config.chart;
    const dashboard = config.dashboard ?? '';
    const filters = config.filters ?? '';
    data = null;
    error = '';
    if (!name) return report(null);
    loadChartData(name, dashboard, filters)
      .then((found) => {
        data = found;
        report(found.truncated ? { tone: 'warning', label: t('kpi.insights.chart.truncated') } : null);
      })
      .catch((e) => {
        error = e instanceof Error ? e.message : String(e);
        report({ tone: 'error', label: error });
      });
  });

  const external = $derived(safeWebUrl(data?.url));
</script>

<div class="flex h-full min-h-0 flex-col gap-2">
  {#if !config.chart}
    <p class="text-sm text-muted-foreground">{t('kpi.insights.widget.choose')}</p>
  {:else if error}
    <p class="text-sm text-destructive">{error}</p>
  {:else if !data}
    <Skeleton class="h-full w-full" />
  {:else}
    <div class="min-h-0 flex-1 overflow-auto"><InsightsChart {data} compact /></div>
    {#if !editing && (external || data.can_export)}
      <div class="flex justify-end gap-2">
        {#if data.can_export && data.chart_type !== 'Number'}
          <Hint text={t('kpi.insights.csv')}>
            <Button variant="ghost" size="icon-sm" href={csvHref(data.name, config.dashboard ?? '')} download aria-label={t('kpi.insights.csv')}>
              <Download size={16} />
            </Button>
          </Hint>
        {/if}
        {#if external}
          <Hint text={t('kpi.insights.open')}>
            <Button variant="ghost" size="icon-sm" href={external} target="_blank" rel="noopener noreferrer" aria-label={t('kpi.insights.open')}>
              <ExternalLink size={16} />
            </Button>
          </Hint>
        {/if}
      </div>
    {/if}
  {/if}
</div>
