<script lang="ts">
  import { LineChart } from 'layerchart';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadHistory, type History, type HistoryRange } from '../../lib/healthApi';
  import { axisLabel, formatRate, seriesFor, type HistoryMetric } from '../../lib/systemHealth';

  /**
   * Verläufe aus PCP (Server 0.1.5): CPU, RAM, Last, Platte, Netz über 1 h, 24 h oder 7 Tage. Ohne
   * PCP auf dem Server ein Hinweis - die Werte oben misst die Erweiterung dann selbst.
   */
  let range = $state<HistoryRange>('24h');
  let history = $state<History | null>(null);
  let error = $state('');

  async function load(next: HistoryRange) {
    range = next;
    try {
      history = await loadHistory(next);
      error = '';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }
  $effect(() => {
    void load('24h');
  });

  type Chart = { metric: HistoryMetric; title: string; unit: 'percent' | 'number' | 'rate'; a: string; b?: string };
  const charts: Chart[] = [
    { metric: 'cpu', title: 'libreworkspace.gesundheit.history.cpu', unit: 'percent', a: 'libreworkspace.gesundheit.history.cpu' },
    { metric: 'mem', title: 'libreworkspace.gesundheit.ram', unit: 'percent', a: 'libreworkspace.gesundheit.ram' },
    { metric: 'load', title: 'libreworkspace.gesundheit.history.load1', unit: 'number', a: 'libreworkspace.gesundheit.history.load1' },
    { metric: 'disk', title: 'libreworkspace.gesundheit.history.disk', unit: 'rate', a: 'libreworkspace.gesundheit.history.read', b: 'libreworkspace.gesundheit.history.write' },
    { metric: 'net', title: 'libreworkspace.gesundheit.history.net', unit: 'rate', a: 'libreworkspace.gesundheit.history.in', b: 'libreworkspace.gesundheit.history.out' }
  ];

  function data(chart: Chart) {
    return seriesFor(history?.points ?? [], chart.metric).map((row) => ({
      ...row,
      label: axisLabel(String(row.t), range, language.locale)
    }));
  }
  function config(chart: Chart): Chart.ChartConfig {
    return {
      a: { label: t(chart.a), color: 'var(--chart-1)' },
      ...(chart.b ? { b: { label: t(chart.b), color: 'var(--chart-4)' } } : {})
    };
  }
  /** Höchstens fünf Beschriftungen auf der Zeitachse - sonst stoßen sie aneinander. */
  function ticks(rows: { label: string }[]): string[] {
    const every = Math.max(1, Math.ceil(rows.length / 5));
    // Nicht ganz am Rand: dort stieße die erste Beschriftung an die der y-Achse.
    return rows.filter((_, i) => i % every === Math.floor(every / 2)).map((r) => r.label);
  }
  function yFormat(chart: Chart) {
    return (value: number) =>
      chart.unit === 'rate' ? formatRate(value, language.locale) : chart.unit === 'percent' ? `${value} %` : String(value);
  }
  function latest(chart: Chart): string {
    const rows = seriesFor(history?.points ?? [], chart.metric);
    const value = rows.at(-1)?.a;
    if (typeof value !== 'number') return '–';
    if (chart.unit === 'percent') return `${Math.round(value)} %`;
    if (chart.unit === 'rate') return formatRate(value, language.locale);
    return value.toLocaleString(language.locale, { maximumFractionDigits: 2 });
  }
</script>

<section class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
      {t('libreworkspace.gesundheit.history')}
      <InfoHint text={t('libreworkspace.gesundheit.historyHint')} />
    </h2>
    <div class="flex items-center gap-2">
      <Contributions name="libreworkspace.health.cockpit" props={{ area: 'metrics' }} />
      <ToggleGroup
        label={t('libreworkspace.gesundheit.history')}
        value={range}
        onchange={(v) => void load(v as HistoryRange)}
        options={[
          { value: '1h', label: t('libreworkspace.gesundheit.history.1h') },
          { value: '24h', label: t('libreworkspace.gesundheit.history.24h') },
          { value: '7d', label: t('libreworkspace.gesundheit.history.7d') }
        ]}
      />
    </div>
  </div>
  {#if error}
    <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{error}</div>
  {:else if !history}
    <Skeleton class="h-48 w-full" />
  {:else if !history.source}
    <div class="flex items-center gap-1.5 rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">
      {t('libreworkspace.gesundheit.history.none')}
      <InfoHint text={t('libreworkspace.gesundheit.history.noneHint')} />
    </div>
  {:else}
    <div class="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {#each charts as chart (chart.metric)}
        {@const rows = data(chart)}
        <div class="space-y-2 rounded-lg border bg-card p-4 sm:p-5">
          <div class="flex items-baseline justify-between gap-2">
            <h3 class="text-sm font-medium">{t(chart.title)}</h3>
            <span class="text-xs text-muted-foreground tabular-nums">{latest(chart)}</span>
          </div>
          {#if chart.b}
            <ul class="flex flex-wrap gap-x-4 text-xs text-muted-foreground">
              <li class="flex items-center gap-1.5"><span class="size-2 rounded-full" style:background="var(--chart-1)"></span>{t(chart.a)}</li>
              <li class="flex items-center gap-1.5"><span class="size-2 rounded-full" style:background="var(--chart-4)"></span>{t(chart.b)}</li>
            </ul>
          {/if}
          {#if rows.length < 2}
            <p class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.history.empty')}</p>
          {:else}
            <Chart.Container config={config(chart)} class="h-36 w-full">
              <LineChart
                data={rows}
                x="label"
                series={[
                  { key: 'a', label: t(chart.a), color: 'var(--chart-1)' },
                  ...(chart.b ? [{ key: 'b', label: t(chart.b), color: 'var(--chart-4)' }] : [])
                ]}
                yDomain={chart.unit === 'percent' ? [0, 100] : undefined}
                padding={{ left: chart.unit === 'rate' ? 64 : 40, bottom: 20 }}
                props={{ xAxis: { ticks: ticks(rows) }, yAxis: { format: yFormat(chart), ticks: 3 }, spline: { 'stroke-width': 1.5 } }}
              >
                {#snippet tooltip()}<Chart.Tooltip />{/snippet}
              </LineChart>
            </Chart.Container>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</section>
