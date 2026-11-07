<script lang="ts">
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadMetric } from '../lib/api';
  import type { MetricRow } from '../types';

  /**
   * Eine Gruppe aus Umami (Seiten, Quellen, Länder …) als Liste mit Anteil - lädt für sich,
   * damit die Detailseite nicht auf alle Gruppen wartet.
   */
  let { siteId, group, days }: { siteId: string; group: string; days: number } = $props();

  let rows = $state<MetricRow[] | null>(null);
  let failed = $state('');

  $effect(() => {
    const key = `${siteId}:${group}:${days}`;
    rows = null;
    failed = '';
    loadMetric(siteId, group, days)
      .then((result) => {
        if (key === `${siteId}:${group}:${days}`) rows = result.rows;
      })
      .catch((e) => (failed = (e as Error).message));
  });

  let total = $derived(Math.max(1, ...(rows ?? []).map((r) => r.y)));
</script>

<section class="space-y-3 rounded-lg border bg-card p-4 sm:p-5">
  <h3 class="text-sm font-medium">{t(`webseiten.group.${group}`)}</h3>
  {#if failed}
    <p class="text-sm text-destructive">{failed}</p>
  {:else if rows === null}
    <Skeleton class="h-24 w-full" />
  {:else if !rows.length}
    <p class="text-sm text-muted-foreground">{t('webseiten.visitors.empty')}</p>
  {:else}
    <ul class="space-y-1 text-sm">
      {#each rows as row (row.x)}
        <li class="relative flex justify-between gap-3 overflow-hidden rounded-sm px-1.5 py-0.5">
          <span class="absolute inset-y-0 left-0 bg-muted" style="width: {(row.y / total) * 100}%" aria-hidden="true"></span>
          <span class="relative min-w-0 truncate" title={row.x}>{row.x || t('webseiten.visitors.none')}</span>
          <span class="relative shrink-0 tabular-nums text-muted-foreground">{row.y}</span>
        </li>
      {/each}
    </ul>
  {/if}
</section>
