<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { BarItem } from '../lib/snap';

  /**
   * Ein Vorschaubild eines Layouts - in der Leiste beim Ziehen (nur zum Ansehen,
   * getroffen wird geometrisch) und im Menü am Maximieren-Knopf (zum Klicken).
   */
  let {
    item,
    active = null,
    onpick
  }: { item: BarItem; active?: number | null; onpick?: (zone: number) => void } = $props();
</script>

<div
  class="bg-muted/40 relative shrink-0 rounded-md border"
  style="width:{item.rect.width}px; height:{item.rect.height}px"
>
  {#each item.zones as zone, i (i)}
    {@const style = `left:${zone.x}px; top:${zone.y}px; width:${zone.width}px; height:${zone.height}px`}
    {@const tone =
      active === i ? 'bg-primary' : 'bg-foreground/15'}
    {#if onpick}
      <button
        type="button"
        aria-label={t(`desktop.snap.${item.layout}.${i}`)}
        class="hover:bg-primary focus-visible:bg-primary absolute rounded-sm transition-colors outline-none motion-reduce:transition-none {tone}"
        {style}
        onclick={() => onpick(i)}
      ></button>
    {:else}
      <div class="absolute rounded-sm transition-colors motion-reduce:transition-none {tone}" {style}></div>
    {/if}
  {/each}
</div>
