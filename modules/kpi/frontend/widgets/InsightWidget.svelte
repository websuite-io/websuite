<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadInsight, type Insight, type Result } from '../api';
  import ResultView from '../components/ResultView.svelte';

  /** Eine gespeicherte Auswertung auf dem Dashboard - frisch gerechnet bei jedem Laden. */
  let { config }: WidgetProps<{ insight?: string }> = $props();

  let data = $state<(Insight & { result: Result }) | null>(null);
  let error = $state('');

  $effect(() => {
    const id = config.insight;
    data = null;
    error = '';
    if (!id) return;
    loadInsight(id)
      .then((found) => (data = found))
      .catch((e) => (error = e instanceof Error ? e.message : String(e)));
  });
</script>

<div class="flex h-full min-h-0 flex-col overflow-auto">
  {#if !config.insight}
    <p class="text-sm text-muted-foreground">{t('kpi.widget.choose')}</p>
  {:else if error}
    <p class="text-sm text-destructive">{error}</p>
  {:else if !data}
    <Skeleton class="h-full w-full" />
  {:else}
    <a href="/kpi/{data.id}" class="mb-2 truncate text-sm font-medium hover:underline">{data.name}</a>
    <div class="min-h-0 flex-1"><ResultView spec={data.spec} result={data.result} compact /></div>
  {/if}
</div>
