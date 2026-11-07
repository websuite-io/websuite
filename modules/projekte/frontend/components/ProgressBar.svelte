<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { Progress } from '../types';

  /** Erledigte von allen Aufgaben - Balken und Zahl; ohne Aufgaben ein Strich. */
  let { progress }: { progress: Progress | undefined } = $props();

  let share = $derived(progress && progress.total ? progress.done / progress.total : 0);
</script>

{#if !progress || !progress.total}
  <span class="text-muted-foreground">–</span>
{:else}
  <span class="inline-flex items-center gap-2" title={t('projekte.progress', { done: progress.done, total: progress.total })}>
    <span class="h-1.5 w-16 overflow-hidden rounded-full bg-muted">
      <span class="block h-full rounded-full bg-primary" style="width: {share * 100}%"></span>
    </span>
    <span class="text-xs tabular-nums text-muted-foreground">{progress.done}/{progress.total}</span>
  </span>
{/if}
