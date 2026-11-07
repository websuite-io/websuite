<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadOverview } from '../lib/api';
  import { canAnalyze } from '../lib/rights';
  import NoRight from '../components/NoRight.svelte';
  import type { CampaignOverview, CampaignRow } from '../types';

  /**
   * Je Kampagne (oder Quelle): Besucher aus Umami, Leads nach erstem Kontakt, Termine und
   * Kunden aus dem CRM (je Organisation), dazu die Quoten. Ein Klick führt zu den Einsendungen dieser Kampagne.
   */

  const PERIODS = [7, 30, 90, 365];

  let days = $state(30);
  let by = $state<'campaign' | 'source'>('campaign');
  let data = $state<CampaignOverview | null>(null);
  let failed = $state('');

  onMount(() => void requireUser());

  $effect(() => {
    const wanted = `${days}:${by}`;
    data = null;
    failed = '';
    if (!$canAnalyze) return;
    loadOverview(days, by)
      .then((result) => {
        if (wanted === `${days}:${by}`) data = result;
      })
      .catch((e) => (failed = (e as Error).message));
  });

  const percent = (value: number | null) => (value === null ? '–' : `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })} %`);

  function openLeads(row: CampaignRow) {
    const key = by === 'campaign' ? 'kampagne' : 'quelle';
    if (row.key) goto(`/kampagnen/einsendungen?${key}=${encodeURIComponent(row.key)}`);
  }

  const selectClass = 'h-9 rounded-md border border-input bg-background px-2 text-sm';
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('kampagnen.overview.title')}<InfoHint text={t('kampagnen.overview.hint')} /></h1>
      <div class="flex flex-wrap gap-2" hidden={!$canAnalyze}>
        <select class={selectClass} bind:value={by} aria-label={t('kampagnen.overview.groupBy')}>
          <option value="campaign">{t('kampagnen.overview.byCampaign')}</option>
          <option value="source">{t('kampagnen.overview.bySource')}</option>
        </select>
        <select class={selectClass} bind:value={days} aria-label={t('kampagnen.overview.period')}>
          {#each PERIODS as option (option)}<option value={option}>{t('kampagnen.overview.days', { count: option })}</option>{/each}
        </select>
      </div>
    </div>

    {#if !$canAnalyze}
      <NoRight />
    {:else if failed}
      <p class="text-sm text-destructive">{t('kampagnen.notLoaded', { error: failed })}</p>
    {:else if !data}
      <Skeleton class="h-64 w-full" />
    {:else}
      <dl class="grid grid-cols-2 gap-4 rounded-lg border bg-card p-4 sm:grid-cols-3 sm:p-5 lg:grid-cols-6">
        {#each [
          ['visitors', data.umami ? String(data.totals.visitors) : '–'],
          ['leads', String(data.totals.leads)],
          ['visitorToLead', percent(data.totals.visitor_to_lead)],
          ['appointments', String(data.totals.appointments)],
          ['customers', String(data.totals.customers)],
          ['leadToCustomer', percent(data.totals.lead_to_customer)]
        ] as [key, value] (key)}
          <div class="space-y-0.5">
            <dt class="flex items-center gap-1 text-xs text-muted-foreground">
              {t(`kampagnen.overview.${key}`)}
              {#if key === 'visitors' && !data.umami}<InfoHint text={t('kampagnen.overview.noUmami')} />{/if}
            </dt>
            <dd class="text-2xl font-semibold tracking-tight tabular-nums">{value}</dd>
          </div>
        {/each}
      </dl>

      {#if !data.rows.length}
        <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('kampagnen.overview.empty')}</div>
      {:else}
        <div class="overflow-x-auto rounded-lg border bg-card">
          <Table.Root>
            <Table.Header>
              <Table.Row>
                <Table.Head>{by === 'campaign' ? t('kampagnen.field.campaign') : t('kampagnen.field.source')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.visitors')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.leads')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.visitorToLead')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.appointments')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.customers')}</Table.Head>
                <Table.Head class="text-right">{t('kampagnen.overview.leadToCustomer')}</Table.Head>
              </Table.Row>
            </Table.Header>
            <Table.Body>
              {#each data.rows as row (row.key)}
                <Table.Row class={row.key ? 'cursor-pointer' : ''} onclick={() => openLeads(row)}>
                  <Table.Cell class="font-medium">{row.key || t('kampagnen.overview.withoutKey')}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{data.umami ? row.visitors : '–'}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{row.leads}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{percent(row.visitor_to_lead)}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{row.appointments}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{row.customers}</Table.Cell>
                  <Table.Cell class="text-right tabular-nums">{percent(row.lead_to_customer)}</Table.Cell>
                </Table.Row>
              {/each}
            </Table.Body>
          </Table.Root>
        </div>
      {/if}
    {/if}
  </div>
</PageShell>
