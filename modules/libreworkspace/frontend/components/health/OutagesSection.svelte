<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import * as Select from '#core/design/ui/select/index.ts';
  import * as Table from '#core/design/ui/table/index.ts';
  import { saveHealthSettings, type HealthSettings, type OutagesResponse } from '../../lib/healthApi';
  import { availabilityTone, formatAvailability, formatDuration, partDot, TONE_DOT } from '../../lib/serverHealth';

  /**
   * Ausfälle der Apps und ihrer Teile - Verfügbarkeit je App (24 h, 7, 30, 90 Tage) und die Liste.
   * Der Abstand der Blicke ist die Genauigkeit der Dauer; ein Administrator stellt ihn hier ein.
   */
  let {
    data,
    staff,
    onsaved
  }: { data: OutagesResponse; staff: boolean; onsaved: (settings: HealthSettings) => void } = $props();

  const EVERY = [1, 2, 5, 10, 15];

  async function setEvery(value: string) {
    try {
      const saved = await saveHealthSettings({ every: Number(value) });
      onsaved(saved);
      toast.success(t('libreworkspace.gesundheit.everySaved', { minutes: saved.every }));
    } catch (e) {
      toast.error(t('libreworkspace.gesundheit.saveFailed'), { description: e instanceof Error ? e.message : String(e) });
    }
  }

  function stateLabel(state: string): string {
    const known = ['degraded', 'stopped', 'failed', 'unknown', 'running'];
    if (known.includes(state)) return t(`libreworkspace.health.${state}`);
    if (state === 'trouble' || state === 'down') return t(`libreworkspace.gesundheit.part.${state}`);
    return state;
  }

  function stateDot(state: string): string {
    if (state === 'degraded' || state === 'trouble') return 'bg-warning';
    if (state === 'stopped') return 'bg-muted-foreground';
    return partDot('down');
  }
</script>

<section class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
      {t('libreworkspace.gesundheit.outages')}
      <InfoHint text={t('libreworkspace.gesundheit.outagesHint')} />
    </h2>
    {#if staff}
      <Select.Root type="single" value={String(data.settings.every)} onValueChange={(v) => v && void setEvery(v)}>
        <Select.Trigger class="w-44" aria-label={t('libreworkspace.gesundheit.every')}>
          {t('libreworkspace.gesundheit.everyValue', { minutes: data.settings.every })}
        </Select.Trigger>
        <Select.Content>
          {#each EVERY as minutes (minutes)}
            <Select.Item value={String(minutes)}>{t('libreworkspace.gesundheit.everyValue', { minutes })}</Select.Item>
          {/each}
        </Select.Content>
      </Select.Root>
    {/if}
  </div>

  {#if !data.outages.length}
    <div class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">
      {t('libreworkspace.gesundheit.noOutages')}
    </div>
  {:else}
    {#if data.availability.length}
      <div class="overflow-x-auto rounded-lg border bg-card">
        <Table.Root>
          <Table.Header>
            <Table.Row>
              <Table.Head>{t('libreworkspace.gesundheit.app')}</Table.Head>
              {#each data.windows as window (window)}
                <Table.Head class="text-right">{t(`libreworkspace.gesundheit.window.${window}`)}</Table.Head>
              {/each}
              <Table.Head class="text-right">{t('libreworkspace.gesundheit.count')}</Table.Head>
              <Table.Head class="text-right">{t('libreworkspace.gesundheit.longest')}</Table.Head>
              <Table.Head class="text-right">{t('libreworkspace.gesundheit.mean')}</Table.Head>
            </Table.Row>
          </Table.Header>
          <Table.Body>
            {#each data.availability as row (row.app)}
              <Table.Row>
                <Table.Cell class="font-medium">{row.name}</Table.Cell>
                {#each data.windows as window (window)}
                  {@const value = row.availability[window]}
                  <Table.Cell class="text-right tabular-nums">
                    <span class="inline-flex items-center gap-1.5">
                      <span class="size-1.5 rounded-full {TONE_DOT[availabilityTone(value)]}" aria-hidden="true"></span>
                      {formatAvailability(value)}
                    </span>
                  </Table.Cell>
                {/each}
                <Table.Cell class="text-right tabular-nums">{row.count}</Table.Cell>
                <Table.Cell class="text-right tabular-nums">{formatDuration(row.longest_seconds)}</Table.Cell>
                <Table.Cell class="text-right tabular-nums">{formatDuration(row.mean_seconds)}</Table.Cell>
              </Table.Row>
            {/each}
          </Table.Body>
        </Table.Root>
      </div>
    {/if}

    <div class="overflow-x-auto rounded-lg border bg-card">
      <Table.Root>
        <Table.Header>
          <Table.Row>
            <Table.Head>{t('libreworkspace.gesundheit.app')}</Table.Head>
            <Table.Head>{t('libreworkspace.gesundheit.part')}</Table.Head>
            <Table.Head>{t('libreworkspace.gesundheit.start')}</Table.Head>
            <Table.Head class="text-right">{t('libreworkspace.gesundheit.duration')}</Table.Head>
            <Table.Head>{t('libreworkspace.gesundheit.state')}</Table.Head>
          </Table.Row>
        </Table.Header>
        <Table.Body>
          {#each data.outages as outage (outage.id)}
            <Table.Row>
              <Table.Cell class="font-medium">{outage.app_name}</Table.Cell>
              <Table.Cell class="max-w-48 truncate font-mono text-xs">{outage.part || t('libreworkspace.gesundheit.wholeApp')}</Table.Cell>
              <Table.Cell class="whitespace-nowrap tabular-nums">{new Date(outage.started_at).toLocaleString()}</Table.Cell>
              <Table.Cell class="text-right whitespace-nowrap tabular-nums">
                {formatDuration(outage.duration_seconds)}{#if outage.open}<span class="text-muted-foreground">{` · ${t('libreworkspace.gesundheit.ongoing')}`}</span>{/if}
              </Table.Cell>
              <Table.Cell>
                <span class="inline-flex items-center gap-1.5">
                  <Hint text={stateLabel(outage.state)}>
                    <span class="size-2 shrink-0 rounded-full {stateDot(outage.state)}" role="img" aria-label={stateLabel(outage.state)}></span>
                  </Hint>
                  <span class="text-xs text-muted-foreground">{stateLabel(outage.state)}</span>
                </span>
              </Table.Cell>
            </Table.Row>
          {/each}
        </Table.Body>
      </Table.Root>
    </div>
  {/if}
</section>
