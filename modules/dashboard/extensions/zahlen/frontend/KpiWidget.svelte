<!--
  Kennzahl: wie oft ein Ereignis im Zeitraum geschah, die Veränderung zum Zeitraum davor und darunter
  der Verlauf je Tag - echte Werte aus dem Ereignisspeicher (`/api/dashboard/zahlen/series`).
-->
<script lang="ts">
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import Hint from '#core/design/Hint.svelte';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { AreaChart } from 'layerchart';
  import { TrendingDown, TrendingUp } from '@lucide/svelte';
  import { change, daysOf, failureKind, KPI_DAYS, loadSeries, points, type Series } from './zahlen';

  let { config, size, report }: WidgetProps<{ kind?: string; days?: string }> = $props();

  let series = $state<Series | null>(null);
  let error = $state<{ kind: 'setup' | 'error'; detail: string } | null>(null);

  const kind = $derived(typeof config.kind === 'string' ? config.kind : '');
  const days = $derived(daysOf(config.days, KPI_DAYS, '7'));
  const delta = $derived(series ? change(series.total, series.previous_total) : null);
  const data = $derived(series ? points(series, language.locale) : []);
  const chartConfig = $derived({ value: { label: t('dashboard.zahlen.current'), color: 'var(--chart-1)' } } satisfies Chart.ChartConfig);
  const number = (v: number) => v.toLocaleString(language.locale);

  $effect(() => {
    const wanted = kind;
    const span = days;
    series = null;
    error = null;
    if (!wanted) return report(null);
    let alive = true;
    loadSeries(wanted, span)
      .then((found) => {
        if (!alive) return;
        series = found;
        report(found.truncated ? { tone: 'warning', label: t('dashboard.zahlen.truncated') } : null);
      })
      .catch((e) => {
        if (!alive) return;
        error = { kind: failureKind(e), detail: e instanceof Error ? e.message : String(e) };
        report({ tone: error.kind === 'setup' ? 'neutral' : 'error', label: t(error.kind === 'setup' ? 'dashboard.zahlen.missing' : 'dashboard.zahlen.failed') });
      });
    return () => (alive = false);
  });
</script>

{#if !kind}
  <WidgetNotice kind="setup" text={t('dashboard.zahlen.choose')} detail={t('dashboard.zahlen.chooseHint')} />
{:else if error}
  <WidgetNotice
    kind={error.kind}
    text={t(error.kind === 'setup' ? 'dashboard.zahlen.missing' : 'dashboard.zahlen.failed')}
    detail={error.kind === 'setup' ? t('dashboard.zahlen.missingHint') : error.detail}
  />
{:else if !series}
  <WidgetNotice kind="loading" text={t('dashboard.zahlen.loading')} />
{:else}
  <div class="flex h-full flex-col">
    <div class="flex flex-wrap items-baseline gap-x-2">
      <p class="text-2xl font-semibold tracking-tight tabular-nums">{number(series.total)}</p>
      <Hint text={t('dashboard.zahlen.changeHint', { days, previous: number(series.previous_total) })}>
        {#if delta === null}
          <span class="text-xs text-muted-foreground">{t('dashboard.zahlen.noChange')}</span>
        {:else}
          <span class="flex items-center gap-0.5 text-xs font-medium {delta >= 0 ? 'text-success' : 'text-destructive'}">
            {#if delta >= 0}<TrendingUp class="size-3.5" aria-hidden="true" />{:else}<TrendingDown class="size-3.5" aria-hidden="true" />{/if}
            {(delta * 100).toLocaleString(language.locale, { maximumFractionDigits: 1, signDisplay: 'always' })} %
          </span>
        {/if}
      </Hint>
    </div>
    {#if size.h >= 2}
      <Chart.Container config={chartConfig} class="mt-auto aspect-auto h-12 w-full">
        <AreaChart
          {data}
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
{/if}
