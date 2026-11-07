<script lang="ts">
  import { AreaChart, BarChart, LineChart, PieChart } from 'layerchart';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import { Stat, change } from '#core/design/ui/stat/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { ChartData, NumberColumn } from './api';
  import { formatCell, formatNumber, toNumber } from './format';

  /**
   * Ein Diagramm aus Insights, gezeichnet von der WebSuite - mit den Bausteinen des Core (Diagramme,
   * Tabelle, Kennzahl) und den Farben `--series-1..8`. Was nur Insights zeichnet (Karte, Sankey,
   * Heatmap), steht als Satz da; „In Insights öffnen“ hat der Rahmen.
   */
  let { data, compact = false }: { data: ChartData; compact?: boolean } = $props();

  const kind = $derived(data.chart_type);
  const typeOf = (name: string | undefined) => data.columns.find((c) => c.name === name)?.type ?? 'String';
  const color = (i: number) => `var(--series-${(i % 8) + 1})`;

  // Bar, Line, Area: Achse `x`, je Wert eine Reihe `s0…` (Spaltennamen aus Insights sind keine sicheren Schlüssel).
  const ys = $derived(data.config.y ?? []);
  const series = $derived(ys.map((y, i) => ({ key: `s${i}`, label: y, color: color(i) })));
  const rows = $derived(
    data.rows.map((row) => ({
      x: formatCell(row[data.config.x ?? ''], data.config.x_type ?? 'String', language.locale),
      ...Object.fromEntries(ys.map((y, i) => [`s${i}`, toNumber(row[y]) ?? 0]))
    }))
  );
  const config = $derived(Object.fromEntries(series.map((s) => [s.key, { label: s.label, color: s.color }])) satisfies Chart.ChartConfig);

  // Row, Funnel, Donut: Beschriftung und ein Wert.
  const pairs = $derived.by(() => {
    const label = kind === 'Row' ? data.config.x : data.config.label;
    const value = kind === 'Row' ? ys[0] : data.config.value;
    const list = data.rows.map((row, i) => ({
      key: `p${i}`,
      label: formatCell(row[label ?? ''], typeOf(label), language.locale),
      value: toNumber(row[value ?? '']) ?? 0
    }));
    const max = data.config.max_slices;
    if (kind !== 'Donut' || !max || list.length <= max) return list;
    const rest = list.slice(max - 1).reduce((sum, p) => sum + p.value, 0);
    return [...list.slice(0, max - 1), { key: 'rest', label: t('kpi.insights.chart.rest'), value: rest }];
  });
  const pairMax = $derived(Math.max(1, ...pairs.map((p) => p.value)));
  const pieConfig = $derived(Object.fromEntries(pairs.map((p, i) => [p.key, { label: p.label, color: color(i) }])) satisfies Chart.ChartConfig);

  const numbers = $derived(kind === 'Number' ? ((data.config.columns ?? []) as NumberColumn[]) : []);
  const tableColumns = $derived(kind === 'Table' ? data.columns : []);
  const plain = (value: unknown) => (toNumber(value) ?? 0).toLocaleString(language.locale, { maximumFractionDigits: 2 });
</script>

{#if !data.supported}
  <p class="text-sm text-muted-foreground">{t('kpi.insights.chart.unsupported', { kind })}</p>
{:else if !data.rows.length}
  <p class="text-sm text-muted-foreground">{t('kpi.insights.chart.empty')}</p>
{:else if kind === 'Number'}
  <div class="grid gap-4 {numbers.length > 1 ? 'sm:grid-cols-2' : ''}">
    {#each numbers as column (column.column)}
      {@const current = toNumber(column.value)}
      {@const before = toNumber(column.previous)}
      <Stat
        label={numbers.length > 1 ? column.column : t('kpi.insights.chart.current')}
        value={formatNumber(column, column.value, language.locale)}
        delta={data.config.comparison ? change(current, before) : undefined}
        better={data.config.better ?? 'up'}
        deltaHint={data.config.comparison ? t('kpi.insights.chart.previous', { value: formatNumber(column, column.previous, language.locale) }) : undefined}
      />
    {/each}
  </div>
{:else if kind === 'Table'}
  <div class="overflow-x-auto">
    <Table.Root>
      <Table.Header>
        <Table.Row>
          {#each tableColumns as column (column.name)}
            <Table.Head class={column.type === 'Integer' || column.type === 'Decimal' ? 'text-right' : ''}>{column.name}</Table.Head>
          {/each}
        </Table.Row>
      </Table.Header>
      <Table.Body>
        {#each data.rows as row, r (r)}
          <Table.Row>
            {#each tableColumns as column (column.name)}
              <Table.Cell class={column.type === 'Integer' || column.type === 'Decimal' ? 'text-right tabular-nums' : ''}>
                {formatCell(row[column.name], column.type, language.locale)}
              </Table.Cell>
            {/each}
          </Table.Row>
        {/each}
      </Table.Body>
    </Table.Root>
  </div>
{:else if kind === 'Row' || kind === 'Funnel'}
  <ul class="space-y-2">
    {#each pairs as pair, i (pair.key)}
      <li class="grid grid-cols-[minmax(0,8rem)_1fr_auto] items-center gap-2 text-sm sm:grid-cols-[minmax(0,12rem)_1fr_auto]">
        <span class="truncate text-muted-foreground" title={pair.label}>{pair.label}</span>
        <Hint text={`${pair.label}: ${plain(pair.value)}`}>
          <span class="block h-5 w-full rounded-sm bg-muted/60 {kind === 'Funnel' ? 'flex justify-center' : ''}">
            <span class="block h-full rounded-sm" style:width="{(pair.value / pairMax) * 100}%" style:background={color(kind === 'Funnel' ? i : 0)}></span>
          </span>
        </Hint>
        <span class="text-right tabular-nums">{plain(pair.value)}</span>
      </li>
    {/each}
  </ul>
{:else if kind === 'Donut'}
  <div class="flex h-full min-h-0 min-w-0 flex-col gap-2">
    <Chart.Container config={pieConfig} class="{compact ? 'min-h-0 flex-1' : 'h-56'} w-full">
      <PieChart data={pairs} key="key" value="value" c="key" cRange={pairs.map((_, i) => color(i))} innerRadius={-20} padding={8}>
        {#snippet tooltip()}<Chart.Tooltip hideLabel />{/snippet}
      </PieChart>
    </Chart.Container>
    <ul class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
      {#each pairs as pair, i (pair.key)}
        <li class="flex items-center gap-1.5"><span class="inline-block size-2.5 rounded-full" style:background={color(i)}></span>{pair.label} · {plain(pair.value)}</li>
      {/each}
    </ul>
  </div>
{:else}
  <div class="flex h-full min-h-0 min-w-0 flex-col gap-2">
    {#if series.length > 1}
      <ul class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {#each series as s (s.key)}
          <li class="flex items-center gap-1.5"><span class="inline-block size-2.5 rounded-full" style:background={s.color}></span>{s.label}</li>
        {/each}
      </ul>
    {/if}
    <Chart.Container {config} class="{compact ? 'min-h-0 flex-1' : 'h-64'} w-full">
      {#if kind === 'Bar'}
        <BarChart data={rows} x="x" {series} seriesLayout={data.config.stack ? 'stack' : 'group'} padding={{ left: 36, bottom: 20 }} props={{ xAxis: { tickOcclusion: { padding: 8 } } }}>
          {#snippet tooltip()}<Chart.Tooltip />{/snippet}
        </BarChart>
      {:else if data.config.area}
        <AreaChart data={rows} x="x" {series} seriesLayout={data.config.stack ? 'stack' : 'overlap'} padding={{ left: 36, bottom: 20 }} props={{ area: { 'fill-opacity': 0.15 }, xAxis: { tickOcclusion: { padding: 8 } } }}>
          {#snippet tooltip()}<Chart.Tooltip />{/snippet}
        </AreaChart>
      {:else}
        <LineChart data={rows} x="x" {series} padding={{ left: 36, bottom: 20 }} props={{ xAxis: { tickOcclusion: { padding: 8, priority: 'start-end' } } }}>
          {#snippet tooltip()}<Chart.Tooltip />{/snippet}
        </LineChart>
      {/if}
    </Chart.Container>
  </div>
{/if}
