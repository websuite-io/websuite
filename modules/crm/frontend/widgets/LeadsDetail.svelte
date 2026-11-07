<!--
  Die große Ansicht des Widgets „Organisationen“ (`detail`): alle Status mit der Zahl der
  Organisationen darin, gezählt am Server wie im Widget. Status ohne Organisation fallen weg.
-->
<script lang="ts">
  import { onMount } from 'svelte';
  import { db } from '#core/api/db.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetDetailProps } from '#core/shell/widgets.ts';
  import { LEAD_STATUSES } from '../lib/status';

  let { close }: WidgetDetailProps = $props();

  let counts = $state<Record<string, number> | null>(null);

  onMount(async () => {
    const found: Record<string, number> = {};
    await Promise.all(
      LEAD_STATUSES.map(async ({ value }) => {
        const { count, error } = (await db.from('crm_organizations').select('*', { count: 'exact', head: true }).eq('status', value)) as {
          count?: number;
          error: unknown;
        };
        if (!error) found[value] = count ?? 0;
      })
    );
    counts = found;
  });

  const rows = $derived(counts ? LEAD_STATUSES.filter((s) => (counts?.[s.value] ?? 0) > 0) : []);
  const total = $derived(counts ? Object.values(counts).reduce((sum, n) => sum + n, 0) : 0);
  const largest = $derived(Math.max(1, ...rows.map((s) => counts?.[s.value] ?? 0)));
</script>

<div class="space-y-4">
  {#if counts === null}
    <p class="text-sm text-muted-foreground">…</p>
  {:else if rows.length === 0}
    <div class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('crm.widget.leads.none')}</div>
  {:else}
    <ul class="space-y-2">
      {#each rows as status (status.value)}
        {@const n = counts[status.value] ?? 0}
        <li class="grid grid-cols-[minmax(0,10rem)_1fr_3rem] items-center gap-3 text-sm">
          <span class="truncate"><Badge variant={status.variant}>{t(status.labelKey)}</Badge></span>
          <span class="h-2 overflow-hidden rounded-full bg-muted">
            <span class="block h-full rounded-full bg-primary" style="width: {(n / largest) * 100}%"></span>
          </span>
          <span class="text-right tabular-nums">{n}</span>
        </li>
      {/each}
    </ul>
  {/if}
  <div class="flex flex-wrap items-center justify-between gap-2">
    <p class="text-sm text-muted-foreground">{t('crm.widget.leads.total', { count: total })}</p>
    <Button href="/crm" onclick={close}>{t('crm.widget.leads.toList')}</Button>
  </div>
</div>
