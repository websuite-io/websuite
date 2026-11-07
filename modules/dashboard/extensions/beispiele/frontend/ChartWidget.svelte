<!-- Linie, Fläche, Balken oder Kreis über zwei Wochen - **Beispieldaten** (`lib/sample.ts`). -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import { AreaChart, BarChart, LineChart, PieChart } from 'layerchart';
  import { CATEGORIES, series } from './sample';

  let { config }: WidgetProps<{ kind?: string }> = $props();

  const data = series(7, 14, 120, 0.02);
  const chartConfig = {
    value: { label: t('dashboard.beispiele.chart.thisWeek'), color: 'var(--chart-1)' },
    previous: { label: t('dashboard.beispiele.chart.lastWeek'), color: 'var(--chart-2)' }
  } satisfies Chart.ChartConfig;
  const pieConfig = Object.fromEntries(
    CATEGORIES.map((c, i) => [c.key, { label: c.key, color: `var(--chart-${i + 1})` }])
  ) satisfies Chart.ChartConfig;
  const seriesList = [
    { key: 'value', label: chartConfig.value.label, color: chartConfig.value.color },
    { key: 'previous', label: chartConfig.previous.label, color: chartConfig.previous.color }
  ];
  const kind = $derived(String(config.kind ?? 'area'));
</script>

{#if kind === 'pie'}
  <Chart.Container config={pieConfig} class="h-full w-full">
    <PieChart
      data={CATEGORIES}
      key="key"
      value="value"
      c="key"
      cRange={CATEGORIES.map((_, i) => `var(--chart-${i + 1})`)}
      innerRadius={-20}
      padding={8}
    >
      {#snippet tooltip()}<Chart.Tooltip hideLabel />{/snippet}
    </PieChart>
  </Chart.Container>
{:else}
  <Chart.Container config={chartConfig} class="h-full w-full">
    {#if kind === 'bar'}
      <BarChart {data} x="label" series={seriesList} seriesLayout="group" padding={{ left: 28, bottom: 20 }}>
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </BarChart>
    {:else if kind === 'line'}
      <LineChart {data} x="label" series={seriesList} padding={{ left: 28, bottom: 20 }}>
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </LineChart>
    {:else}
      <AreaChart
        {data}
        x="label"
        series={seriesList}
        seriesLayout="overlap"
        padding={{ left: 28, bottom: 20 }}
        props={{ area: { 'fill-opacity': 0.15 } }}
      >
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </AreaChart>
    {/if}
  </Chart.Container>
{/if}
