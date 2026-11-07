<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { CircleCheck, CircleAlert, CircleX, CircleDashed, ChevronDown } from '@lucide/svelte';
  import { summarizeDelivery, type RuleResult } from '#modules/scripts/frontend/lib/deliveryRules.ts';
  import MetricChart from './MetricChart.svelte';
  import { trendSeries, type DeliveryRun } from '#modules/scripts/frontend/lib/deliveryRuns.ts';

  interface Props {
    rules: RuleResult[];
    analysing?: boolean;
    error?: string;
    /** Offered when rules had to be dropped for want of audio. */
    onEnableCapture?: () => void;
    /** Previous runs of this script, oldest first. */
    history?: DeliveryRun[];
  }

  let { rules, analysing = false, error = '', onEnableCapture, history = [] }: Props = $props();

  /** Only one rule is expanded at a time - the column is narrow. */
  let openId = $state<string | null>(null);

  // A rule that could not be measured is noise, not information - it is left
  // out entirely and named once in a single line below.
  let measured = $derived(rules.filter((r) => r.rating !== 'unknown'));
  let needAudio = $derived(rules.filter((r) => r.missing === 'audio'));
  let needData = $derived(rules.filter((r) => r.missing === 'data'));
  let summary = $derived(summarizeDelivery(measured));

  const ICON = {
    good: CircleCheck,
    ok: CircleAlert,
    weak: CircleX,
    unknown: CircleDashed
  } as const;

  // Status colours, not series colours: reserved for state and always paired
  // with an icon and a label, never carrying the meaning on their own.
  const TONE = {
    good: 'text-success',
    ok: 'text-warning',
    weak: 'text-destructive',
    unknown: 'text-muted-foreground'
  } as const;
</script>

<div class="space-y-2 rounded-lg border border-muted bg-muted/30 p-3">
  <div class="flex items-baseline justify-between gap-2">
    <p class="text-sm font-medium">{t('scripts.c.delivery.title')}</p>
    {#if analysing}
      <span class="text-xs text-muted-foreground">{t('scripts.ui.wirdAusgewertet')}</span>
    {:else if summary.rated > 0}
      <span class="text-xs text-muted-foreground tabular-nums">
        {t('scripts.c.delivery.greenRange', { good: summary.good, rated: summary.rated })}
      </span>
    {/if}
  </div>

  {#if error}
    <p class="text-xs text-destructive-subtle-foreground">{error}</p>
  {/if}

  <ul class="space-y-1.5">
    {#each measured as rule (rule.id)}
      {@const Icon = ICON[rule.rating]}
      {@const open = openId === rule.id}
      <li class="text-xs">
        <button
          type="button"
          class="flex w-full items-start gap-2 rounded text-left hover:bg-muted/60 disabled:cursor-default disabled:hover:bg-transparent"
          disabled={!rule.series}
          aria-expanded={open}
          onclick={() => (openId = open ? null : rule.id)}
        >
          <Icon class="mt-0.5 h-3.5 w-3.5 shrink-0 {TONE[rule.rating]}" />
          <span class="min-w-0 flex-1">
            <span class="font-medium">{t(rule.label)}</span>
            <span class="text-muted-foreground"> · {t(rule.value, rule.vars)}</span>
            <span class="block text-muted-foreground">{t(rule.hint, rule.vars)}</span>
          </span>
          {#if rule.series}
            <ChevronDown class="mt-0.5 h-3.5 w-3.5 shrink-0 text-muted-foreground transition-transform {open ? 'rotate-180' : ''}" />
          {/if}
        </button>

        {#if open && rule.series}
          {@const trend = trendSeries(history, rule.id, rule.series.unit, rule.series.band)}
          <div class="mt-2 space-y-3 pl-5">
            <MetricChart series={rule.series} label={t(rule.label)} />
            {#if trend}
              <div>
                <p class="mb-1 text-[11px] font-medium text-muted-foreground">{t('scripts.ui.ueberDieDurchlaeufe')}</p>
                <MetricChart series={trend} label={t(rule.label)} />
              </div>
            {/if}
          </div>
        {/if}
      </li>
    {/each}
  </ul>

  {#if measured.length === 0}
    <p class="text-xs text-muted-foreground">{t('scripts.ui.derDurchlaufWarZuKurz')}</p>
  {/if}

  {#if needAudio.length > 0}
    <p class="text-xs text-muted-foreground">
      {t('scripts.c.delivery.needAudio', { rules: needAudio.map((r) => t(r.label)).join(', ') })}
      {#if onEnableCapture}
        <button type="button" class="underline" onclick={onEnableCapture}>{t('scripts.c.delivery.enable')}</button>
      {/if}
    </p>
  {/if}

  {#if needData.length > 0 && measured.length > 0}
    <p class="text-xs text-muted-foreground">
      {t('scripts.c.delivery.needData', { rules: needData.map((r) => t(r.label)).join(', ') })}
    </p>
  {/if}
</div>
