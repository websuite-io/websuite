<script lang="ts">
  import { t, language } from '#core/i18n/i18n.svelte.ts';

  /**
   * Besucher je Tag als schmale Balken - eine Reihe, eine Farbe (`chart-1`), keine Legende:
   * die Überschrift nennt sie. Beim Überfahren steht der Tag mit Besuchern und Aufrufen über
   * dem Diagramm; die Trefferfläche ist die ganze Spalte, nicht nur der Balken.
   */
  let { series }: { series: { day: string; visitors: number; pageviews: number }[] } = $props();

  let hovered = $state<number | null>(null);
  let max = $derived(Math.max(1, ...series.map((p) => p.visitors)));

  const label = (day: string, opts: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'numeric' }) =>
    new Date(`${day}T12:00:00`).toLocaleDateString(language.locale, opts);

  let active = $derived(hovered !== null ? series[hovered] : null);
</script>

<div class="space-y-1.5">
  <p class="h-5 text-xs text-muted-foreground tabular-nums" aria-live="polite">
    {#if active}
      <span class="font-medium text-foreground">{label(active.day, { weekday: 'short', day: 'numeric', month: 'numeric' })}</span>
      · {t('webseiten.visitors.chartPoint', { visitors: active.visitors, pageviews: active.pageviews })}
    {:else}
      {t('webseiten.visitors.chartMax', { count: max })}
    {/if}
  </p>
  <div class="flex h-32 items-end gap-0.5 border-b border-border" role="img" aria-label={t('webseiten.visitors.chart')}>
    {#each series as point, index (point.day)}
      <button
        type="button"
        class="flex h-full min-w-0 flex-1 items-end focus-visible:outline-none"
        onmouseenter={() => (hovered = index)}
        onmouseleave={() => (hovered = null)}
        onfocus={() => (hovered = index)}
        onblur={() => (hovered = null)}
        aria-label="{label(point.day)}: {t('webseiten.visitors.chartPoint', { visitors: point.visitors, pageviews: point.pageviews })}"
      >
        <span
          class="block w-full rounded-t-[4px] bg-chart-1 transition-opacity {hovered !== null && hovered !== index ? 'opacity-40' : ''}"
          style="height: {Math.max(point.visitors ? 2 : 0, (point.visitors / max) * 100)}%"
        ></span>
      </button>
    {/each}
  </div>
  {#if series.length}
    <div class="flex justify-between text-xs text-muted-foreground">
      <span>{label(series[0].day)}</span>
      <span>{label(series[series.length - 1].day)}</span>
    </div>
  {/if}
</div>
