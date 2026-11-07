<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    summarizeProgress,
    LEVEL_LABELS,
    FILLED_LEVELS,
    type ProgressLevel,
    type SectionScores
  } from '#modules/scripts/frontend/lib/progressLevels.ts';

  interface Props {
    /** Typed and spoken score per section. */
    scores: SectionScores[];
    /** Hides the stage breakdown when there is no room for it. */
    compact?: boolean;
  }

  let { scores, compact = false }: Props = $props();

  /**
   * The brand colour at three strengths - the further along, the more solid.
   * Kept here rather than in the stylesheet because it is one rule, not a
   * token anyone else needs.
   */
  const LEVEL_TINT: Record<ProgressLevel, string> = {
    new: 'var(--muted)',
    started: 'color-mix(in oklch, var(--primary) 40%, transparent)',
    advanced: 'color-mix(in oklch, var(--primary) 70%, transparent)',
    mastered: 'var(--primary)'
  };

  let progress = $derived(summarizeProgress(scores));

  // Stacked in the order the stages are reached; sections still at "neu" are
  // the unfilled track, which is what an empty bar already means.
  let segments = $derived(
    FILLED_LEVELS.map((level) => ({
      level,
      count: progress.counts[level],
      share: progress.total > 0 ? (progress.counts[level] / progress.total) * 100 : 0
    })).filter((s) => s.count > 0)
  );

  function title(level: ProgressLevel, count: number): string {
    return t('scripts.level.title', { count, total: progress.total, level: t(LEVEL_LABELS[level]) });
  }
</script>

<!--
  An ordered set of stages, so the colours are one hue getting stronger, not
  four different hues.
  
  The three steps used to be six hex values written into the markup - the only
  literal colours left in the project. They are the brand colour at three
  strengths, so they are now exactly that: one token, three opacities. Which
  also means they follow along when the accent colour is changed.
-->
<div class="space-y-1.5">
  <div class="flex items-baseline justify-between gap-2">
    <span class="text-xs text-muted-foreground">{t('scripts.level.progress')}</span>
    <span class="text-sm font-semibold tabular-nums">{progress.percent}%</span>
  </div>

  <div
    class="flex h-2 w-full gap-[2px] overflow-hidden rounded-full bg-secondary"
    role="progressbar"
    aria-valuenow={progress.percent}
    aria-valuemin={0}
    aria-valuemax={100}
    aria-label={t('scripts.ui.lernfortschritt')}
  >
    {#each segments as segment (segment.level)}
      <div
        class="h-full rounded-full transition-[width]"
        style={`width:${segment.share}%; background:${LEVEL_TINT[segment.level]}`}
        title={title(segment.level, segment.count)}
      ></div>
    {/each}
  </div>

  {#if !compact}
    <!-- The counts double as the legend, so a stage is never identified by
         colour alone - and they are the contrast relief the palette needs. -->
    <div class="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-muted-foreground">
      {#each segments as segment (segment.level)}
        <span class="inline-flex items-center gap-1.5">
          <span
            class="h-2 w-2 shrink-0 rounded-full"
            style={`background:${LEVEL_TINT[segment.level]}`}
          ></span>
          {segment.count} {t(LEVEL_LABELS[segment.level])}
        </span>
      {/each}
      {#if progress.counts.new > 0}
        <span class="inline-flex items-center gap-1.5">
          <span class="h-2 w-2 shrink-0 rounded-full bg-secondary"></span>
          {progress.counts.new} {t(LEVEL_LABELS.new)}
        </span>
      {/if}
    </div>
  {/if}
</div>
