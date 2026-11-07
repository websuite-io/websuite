<!-- Die Seiten auf einen Blick: wie viele, wie viele mit Problemen, wie viele mit Updates. -->
<script lang="ts">
  import { onMount } from 'svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { loadAllSites } from '../lib/api';
  import { summarize } from '../lib/status';

  // Die Grösse braucht dieses Widget nicht; die Props bleiben für den Vertrag.
  let {}: WidgetProps = $props();

  let summary = $state<ReturnType<typeof summarize> | null>(null);
  /** Besucher aller Seiten in 7 Tagen - `null` ohne Umami. */
  let visitors = $state<number | null>(null);

  onMount(async () => {
    const sites = await loadAllSites().catch(() => []);
    summary = summarize(sites);
    const counted = sites.filter((s) => s.visitors_7d != null);
    visitors = counted.length ? counted.reduce((sum, s) => sum + (s.visitors_7d ?? 0), 0) : null;
  });
</script>

<div class="flex h-full flex-col gap-1">
  <p><span class="text-3xl font-semibold tracking-tight tabular-nums">{summary?.total ?? '–'}</span> <span class="text-muted-foreground">{t('webseiten.widget.sites')}</span></p>
  {#if summary}
    <p class="flex flex-wrap gap-x-3 text-sm">
      {#if summary.down}<span class="flex items-center gap-1.5"><span class="size-2 rounded-full bg-destructive"></span>{t('webseiten.widget.down', { count: summary.down })}</span>{/if}
      {#if summary.updates}<span class="flex items-center gap-1.5"><span class="size-2 rounded-full bg-warning"></span>{t('webseiten.widget.updates', { count: summary.updates })}</span>{/if}
      {#if !summary.down && !summary.updates && summary.total}<span class="flex items-center gap-1.5"><span class="size-2 rounded-full bg-success"></span>{t('webseiten.widget.allGood')}</span>{/if}
    </p>
    {#if visitors !== null}<p class="text-sm text-muted-foreground">{t('webseiten.widget.visitors', { count: visitors })}</p>{/if}
  {/if}
</div>
