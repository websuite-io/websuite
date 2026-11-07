<!--
  Verlauf: ein Ereignis je Tag als Fläche, Linie oder Balken, daneben derselbe Tag im Zeitraum davor -
  echte Werte aus dem Ereignisspeicher (`/api/dashboard/zahlen/series`).
-->
<script lang="ts">
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import * as Chart from '#core/design/ui/chart/index.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { AreaChart, BarChart, LineChart } from 'layerchart';
  import { axisTicks, CHART_DAYS, CHART_FORMS, daysOf, failureKind, loadSeries, points, type ChartForm, type Series } from './zahlen';

  let { config, report }: WidgetProps<{ kind?: string; days?: string; form?: string }> = $props();

  let series = $state<Series | null>(null);
  let error = $state<{ kind: 'setup' | 'error'; detail: string } | null>(null);

  const kind = $derived(typeof config.kind === 'string' ? config.kind : '');
  const days = $derived(daysOf(config.days, CHART_DAYS, '30'));
  const form = $derived<ChartForm>((CHART_FORMS as readonly string[]).includes(String(config.form)) ? (config.form as ChartForm) : 'area');
  const data = $derived(series ? points(series, language.locale) : []);
  const axes = $derived({ xAxis: { ticks: axisTicks(data.map((d) => d.label)) }, yAxis: { ticks: 3 } });
  const chartConfig = $derived({
    value: { label: t('dashboard.zahlen.current'), color: 'var(--chart-1)' },
    previous: { label: t('dashboard.zahlen.previous'), color: 'var(--chart-2)' }
  } satisfies Chart.ChartConfig);
  const seriesList = $derived([
    { key: 'value', label: chartConfig.value.label, color: chartConfig.value.color },
    { key: 'previous', label: chartConfig.previous.label, color: chartConfig.previous.color }
  ]);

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
  <Chart.Container config={chartConfig} class="h-full w-full">
    {#if form === 'bar'}
      <BarChart {data} x="label" series={seriesList} seriesLayout="group" padding={{ left: 28, bottom: 20 }} props={axes}>
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </BarChart>
    {:else if form === 'line'}
      <LineChart {data} x="label" series={seriesList} padding={{ left: 28, bottom: 20 }} props={axes}>
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </LineChart>
    {:else}
      <AreaChart {data} x="label" series={seriesList} seriesLayout="overlap" padding={{ left: 28, bottom: 20 }} props={{ ...axes, area: { 'fill-opacity': 0.15 } }}>
        {#snippet tooltip()}<Chart.Tooltip />{/snippet}
      </AreaChart>
    {/if}
  </Chart.Container>
{/if}
