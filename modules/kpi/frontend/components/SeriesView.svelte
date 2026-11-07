<script lang="ts">
  import { LineChart, BarChart } from 'layerchart';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import type { SeriesResult } from '../api';

  /**
   * Zeitreihe: eine Linie je Gruppe in fester Farbfolge (`--series-1..8`), Legende ab zwei
   * Reihen, Tooltip; `table` zeigt dieselben Zahlen als Tabelle.
   */
  let {
    result,
    interval = 'day',
    table = false,
    compact = false,
    grouping = ''
  }: { result: SeriesResult; interval?: string; table?: boolean; compact?: boolean; grouping?: string } = $props();

  const label = (iso: string) => {
    const date = new Date(iso);
    if (interval === 'hour') return date.toLocaleString(language.locale, { day: 'numeric', month: 'numeric', hour: '2-digit' });
    if (interval === 'month') return date.toLocaleDateString(language.locale, { month: 'short', year: '2-digit' });
    return date.toLocaleDateString(language.locale, { day: 'numeric', month: 'numeric' });
  };
  $effect(() => companies.ensure());
  /** Aufgeteilt nach Unternehmen (`company`): der Name statt der Kennung, ohne Unternehmen „ohne“. */
  const groupLabel = (group: string) => {
    if (!group) return t('kpi.col.value');
    if (group === 'None' && grouping === 'company') return t('kpi.group.noCompany');
    return companies.byId(group)?.name ?? group;
  };
  const series = $derived(
    result.series.map((s, i) => ({ key: `s${i}`, label: groupLabel(s.group), color: `var(--series-${(i % 8) + 1})` }))
  );
  const data = $derived(
    result.buckets.map((bucket, b) => ({
      bucket: label(bucket),
      ...Object.fromEntries(result.series.map((s, i) => [`s${i}`, s.values[b] ?? 0]))
    }))
  );
  const config = $derived(Object.fromEntries(series.map((s) => [s.key, { label: s.label, color: s.color }])) satisfies Chart.ChartConfig);
  const number = (value: number | null | undefined) => (value == null ? '–' : value.toLocaleString(language.locale, { maximumFractionDigits: 2 }));
</script>

{#if table}
  <div class="overflow-x-auto">
    <Table.Root>
      <Table.Header>
        <Table.Row>
          <Table.Head>{t('kpi.col.bucket')}</Table.Head>
          {#each series as s (s.key)}<Table.Head class="text-right">{s.label}</Table.Head>{/each}
        </Table.Row>
      </Table.Header>
      <Table.Body>
        {#each result.buckets as bucket, b (bucket)}
          <Table.Row>
            <Table.Cell>{label(bucket)}</Table.Cell>
            {#each result.series as s, i (i)}<Table.Cell class="text-right tabular-nums">{number(s.values[b])}</Table.Cell>{/each}
          </Table.Row>
        {/each}
      </Table.Body>
    </Table.Root>
  </div>
{:else}
  <div class="flex h-full min-h-0 flex-col gap-2">
    {#if series.length > 1}
      <ul class="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {#each series as s (s.key)}
          <li class="flex items-center gap-1.5">
            <span class="inline-block size-2.5 rounded-full" style:background={s.color}></span>{s.label}
          </li>
        {/each}
      </ul>
    {/if}
    <Chart.Container {config} class="{compact ? 'min-h-0 flex-1' : 'h-64'} w-full">
      {#if data.length === 1}
        <BarChart {data} x="bucket" {series} seriesLayout="group" padding={{ left: 32, bottom: 20 }} props={{ xAxis: { tickOcclusion: { padding: 8 } } }}>
          {#snippet tooltip()}<Chart.Tooltip />{/snippet}
        </BarChart>
      {:else}
        <LineChart {data} x="bucket" {series} padding={{ left: 32, bottom: 20 }} props={{ xAxis: { tickOcclusion: { padding: 8, priority: 'start-end' } } }}>
          {#snippet tooltip()}<Chart.Tooltip />{/snippet}
        </LineChart>
      {/if}
    </Chart.Container>
  </div>
{/if}
