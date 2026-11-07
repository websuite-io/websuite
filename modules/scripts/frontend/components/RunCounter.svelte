<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Repeat } from '@lucide/svelte';
  import { runProgress } from '#modules/scripts/frontend/lib/scriptRuns.ts';

  /**
   * „37 / 100 Durchgänge" mit Balken - im Kopf der Skriptseite, also auf allen
   * Unterseiten eines Skripts sichtbar.
   */
  let { count }: { count: number } = $props();

  let progress = $derived(runProgress(count));
</script>

<div
  class="flex min-w-40 items-center gap-2"
  title={t('scripts.ui.runCounterHint', { goal: progress.goal })}
>
  <Repeat size={14} class="shrink-0 text-muted-foreground" />
  <div class="flex-1 space-y-1">
    <div class="flex items-baseline justify-between gap-2 text-xs">
      <span class="font-medium tabular-nums">
        {progress.count} / {progress.goal}
      </span>
      <span class="text-muted-foreground">
        {progress.reached ? t('scripts.ui.zielErreicht') : t('scripts.ui.durchgaenge')}
      </span>
    </div>
    <Progress value={progress.percent} max={100} class="h-1.5" aria-label={t('scripts.ui.runCounterLabel', { count: progress.count, goal: progress.goal })} />
  </div>
</div>
