<script lang="ts">
  import Hint from '#core/design/Hint.svelte';

  /** Waagerechte Balken mit Beschriftung und Wert - für Trichter, Verteilungen, Ranglisten. */
  let { items, color = 'var(--series-1)' }: { items: { label: string; value: number; text: string; hint?: string }[]; color?: string } = $props();

  const max = $derived(Math.max(1, ...items.map((i) => i.value)));
</script>

<ul class="space-y-2">
  {#each items as item, index (index)}
    <li class="grid grid-cols-[minmax(0,8rem)_1fr_auto] items-center gap-2 text-sm sm:grid-cols-[minmax(0,12rem)_1fr_auto]">
      <span class="truncate text-muted-foreground" title={item.label}>{item.label}</span>
      <Hint text={item.hint ?? item.text}>
        <span class="block h-5 w-full rounded-sm bg-muted/60">
          <span class="block h-full rounded-sm" style:width="{(item.value / max) * 100}%" style:background={color}></span>
        </span>
      </Hint>
      <span class="text-right tabular-nums">{item.text}</span>
    </li>
  {/each}
</ul>
