<script lang="ts">
  import * as Table from '#core/design/ui/table/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { formatSeconds, type DurationResult, type FrequencyResult, type FunnelResult, type Result, type RowsResult, type SeriesResult, type Spec } from '../api';
  import Bars from './Bars.svelte';
  import SeriesView from './SeriesView.svelte';
  import Stat from './Stat.svelte';

  /** Das Ergebnis einer Auswertung, je Baustein - auf der Seite und (`compact`) im Widget. */
  let { spec, result, table = false, compact = false }: { spec: Spec; result: Result; table?: boolean; compact?: boolean } = $props();

  const n = (value: number) => value.toLocaleString(language.locale);
  const pct = (value: number) => `${(value * 100).toLocaleString(language.locale, { maximumFractionDigits: 1 })} %`;
  const seconds = (value: number | null | undefined) => formatSeconds(value, language.locale);
  const time = (iso: string) => new Date(iso).toLocaleString(language.locale);

  const empty = $derived.by(() => {
    switch (spec.type) {
      case 'timeseries': return !(result as SeriesResult).series?.length;
      case 'funnel': return !(result as FunnelResult).steps?.[0]?.count;
      case 'duration': return !(result as DurationResult).count && !(result as DurationResult).open;
      case 'frequency': return !(result as FrequencyResult).cases;
      default: return !(result as RowsResult).rows?.length;
    }
  });
</script>

{#if empty}
  <p class="text-sm text-muted-foreground">{t('kpi.result.empty')}</p>
{:else if spec.type === 'timeseries'}
  <SeriesView result={result as SeriesResult} interval={spec.interval} grouping={spec.group_by ?? ''} {table} {compact} />
{:else if spec.type === 'funnel'}
  {@const r = result as FunnelResult}
  <Bars
    items={r.steps.map((s, i) => ({
      label: s.label,
      value: s.count,
      text: i ? `${n(s.count)} · ${pct(s.of_first)}` : n(s.count),
      hint: i ? `${t('kpi.funnel.ofFirst', { rate: pct(s.of_first) })} · ${t('kpi.funnel.ofPrevious', { rate: pct(s.of_previous) })}` : n(s.count)
    }))}
  />
{:else if spec.type === 'duration'}
  {@const r = result as DurationResult}
  <div class="space-y-4">
    <div class="grid grid-cols-2 gap-2 {compact ? '' : 'sm:grid-cols-3 lg:grid-cols-6'}">
      <Stat label={t('kpi.duration.median')} value={seconds(r.median_s)} />
      <Stat label={t('kpi.duration.avg')} value={seconds(r.avg_s)} />
      {#if !compact}
        <Stat label={t('kpi.duration.p90')} value={seconds(r.p90_s)} />
        <Stat label={t('kpi.duration.max')} value={seconds(r.max_s)} />
        <Stat label={t('kpi.duration.count')} value={n(r.count)} />
        <Stat label={t('kpi.duration.open')} value={n(r.open)} />
      {/if}
    </div>
    {#if !compact && r.count}
      <Bars
        items={r.histogram.map((h) => ({
          label: h.upto_s == null ? t('kpi.duration.more') : t('kpi.duration.upto', { time: seconds(h.upto_s) }),
          value: h.count,
          text: n(h.count)
        }))}
      />
      {#if r.longest.length}
        <div class="space-y-1.5">
          <h3 class="text-sm font-medium">{t('kpi.duration.longest')}</h3>
          <Table.Root>
            <Table.Body>
              {#each r.longest as item (item.case)}
                <Table.Row>
                  <Table.Cell class="font-mono text-xs">{item.case}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{seconds(item.seconds)}</Table.Cell>
                </Table.Row>
              {/each}
            </Table.Body>
          </Table.Root>
        </div>
      {/if}
    {/if}
  </div>
{:else if spec.type === 'frequency'}
  {@const r = result as FrequencyResult}
  <div class="space-y-4">
    <div class="grid grid-cols-2 gap-2 sm:max-w-sm">
      <Stat label={t('kpi.frequency.cases')} value={n(r.cases)} />
      <Stat label={t('kpi.frequency.total')} value={n(r.total)} />
    </div>
    <Bars items={r.distribution.map((d) => ({ label: t('kpi.frequency.times', { times: d.times }), value: d.cases, text: n(d.cases) }))} />
    {#if !compact && r.top.length}
      <div class="space-y-1.5">
        <h3 class="text-sm font-medium">{t('kpi.frequency.top')}</h3>
        <Table.Root>
          <Table.Body>
            {#each r.top as item (item.case)}
              <Table.Row>
                <Table.Cell class="font-mono text-xs">{item.case}</Table.Cell>
                <Table.Cell class="text-right tabular-nums">{n(item.count)}</Table.Cell>
              </Table.Row>
            {/each}
          </Table.Body>
        </Table.Root>
      </div>
    {/if}
  </div>
{:else}
  {@const r = result as RowsResult}
  <div class="space-y-2">
    <p class="text-xs text-muted-foreground">{t('kpi.rows.total', { total: n(r.total), shown: n(r.rows.length) })}</p>
    <div class="overflow-auto {compact ? '' : 'max-h-[32rem]'}">
      <Table.Root>
        <Table.Header>
          <Table.Row>
            <Table.Head>{t('kpi.col.at')}</Table.Head>
            <Table.Head>{t('kpi.col.kind')}</Table.Head>
            <Table.Head>{t('kpi.col.subject')}</Table.Head>
            {#if !compact}<Table.Head>{t('kpi.col.properties')}</Table.Head>{/if}
          </Table.Row>
        </Table.Header>
        <Table.Body>
          {#each r.rows as row, index (index)}
            <Table.Row>
              <Table.Cell class="whitespace-nowrap tabular-nums">{time(row.at)}</Table.Cell>
              <Table.Cell class="font-mono text-xs">{row.kind}</Table.Cell>
              <Table.Cell class="font-mono text-xs">{row.subject_id}</Table.Cell>
              {#if !compact}
                <Table.Cell class="max-w-md truncate font-mono text-xs text-muted-foreground">{JSON.stringify(row.properties)}</Table.Cell>
              {/if}
            </Table.Row>
          {/each}
        </Table.Body>
      </Table.Root>
    </div>
  </div>
{/if}
{#if 'truncated' in result && result.truncated}
  <p class="mt-2 text-xs text-muted-foreground">{t('kpi.truncated')}</p>
{/if}
