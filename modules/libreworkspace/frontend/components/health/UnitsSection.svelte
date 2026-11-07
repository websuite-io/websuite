<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import * as Table from '#core/design/ui/table/index.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { SystemData } from '../../lib/healthApi';
  import { relative } from '../../lib/systemHealth';

  /** Dienste und Timer (Server 0.1.5): fehlgeschlagene Units, Timer mit letztem und nächstem Lauf. */
  let { data }: { data: SystemData['units'] } = $props();
  const now = Date.now();
</script>

<section class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
      {t('libreworkspace.gesundheit.units')}
      <InfoHint text={t('libreworkspace.gesundheit.unitsHint')} />
    </h2>
    <Contributions name="libreworkspace.health.cockpit" props={{ area: 'services' }} />
  </div>
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    {#if !data.failed.units.length}
      <p class="flex items-center gap-2 text-sm">
        <span class="size-2 shrink-0 rounded-full bg-success" aria-hidden="true"></span>{t('libreworkspace.gesundheit.unitsNoneFailed')}
      </p>
    {:else}
      <ul class="space-y-2 text-sm">
        {#each data.failed.units as unit (unit.unit)}
          <li class="flex min-w-0 items-center gap-2">
            <Hint text={t('libreworkspace.gesundheit.unitFailed')}>
              <span class="size-2 shrink-0 rounded-full bg-destructive" role="img" aria-label={t('libreworkspace.gesundheit.unitFailed')}></span>
            </Hint>
            <span class="font-medium">{unit.unit}</span>
            <span class="truncate text-muted-foreground">{unit.description}</span>
          </li>
        {/each}
      </ul>
    {/if}
    {#if data.timers.timers.length}
      <div class="overflow-x-auto rounded-md border">
        <Table.Root>
          <Table.Header>
            <Table.Row>
              <Table.Head>{t('libreworkspace.gesundheit.timer')}</Table.Head>
              <Table.Head>{t('libreworkspace.gesundheit.timerLast')}</Table.Head>
              <Table.Head>{t('libreworkspace.gesundheit.timerNext')}</Table.Head>
            </Table.Row>
          </Table.Header>
          <Table.Body>
            {#each data.timers.timers as timer (timer.unit)}
              <Table.Row>
                <Table.Cell class="font-medium">{timer.unit.replace(/\.timer$/, '')}</Table.Cell>
                <Table.Cell class="text-muted-foreground tabular-nums">
                  <Hint text={timer.last ? new Date(timer.last).toLocaleString(language.locale) : '–'}><span>{relative(timer.last, now, language.locale)}</span></Hint>
                </Table.Cell>
                <Table.Cell class="text-muted-foreground tabular-nums">
                  <Hint text={timer.next ? new Date(timer.next).toLocaleString(language.locale) : '–'}><span>{relative(timer.next, now, language.locale)}</span></Hint>
                </Table.Cell>
              </Table.Row>
            {/each}
          </Table.Body>
        </Table.Root>
      </div>
    {/if}
  </div>
</section>
