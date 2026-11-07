<!-- Eine Kennzahl mit Veränderung zur Vorwoche und Verlauf - **Beispieldaten** (`lib/sample.ts`). -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import { AreaChart } from 'layerchart';
  import { TrendingDown, TrendingUp } from '@lucide/svelte';
  import { kpi, type KpiMetric } from './sample';

  let { config, size }: WidgetProps<{ metric?: KpiMetric }> = $props();

  const data = $derived(kpi((config.metric as KpiMetric) ?? 'revenue'));
  const up = $derived(data.change >= 0);
  const format = (v: number) =>
    data.unit === '€'
      ? v.toLocaleString('de-DE', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })
      : `${v.toLocaleString('de-DE')}${data.unit ? ` ${data.unit}` : ''}`;
  const chartConfig = { value: { label: t('dashboard.beispiele.value'), color: 'var(--chart-1)' } } satisfies Chart.ChartConfig;
</script>

<div class="flex h-full flex-col">
  <div class="flex items-baseline gap-2">
    <p class="text-2xl font-semibold tracking-tight tabular-nums">{format(data.value)}</p>
    <span class="flex items-center gap-0.5 text-xs font-medium {up ? 'text-success' : 'text-destructive'}">
      {#if up}<TrendingUp class="size-3.5" />{:else}<TrendingDown class="size-3.5" />{/if}
      {(data.change * 100).toLocaleString('de-DE', { maximumFractionDigits: 1, signDisplay: 'always' })} %
    </span>
  </div>
  {#if size.h >= 2}
    <Chart.Container config={chartConfig} class="mt-auto aspect-auto h-12 w-full">
      <AreaChart
        data={data.data}
        x="day"
        y="value"
        axis={false}
        grid={false}
        series={[{ key: 'value', color: chartConfig.value.color }]}
        props={{ area: { 'fill-opacity': 0.15, line: { class: 'stroke-[1.5]' } } }}
      />
    </Chart.Container>
  {/if}
</div>
