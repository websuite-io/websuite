<script lang="ts">
  import { icon as iconOf } from '#core/shell/icons.ts';
  import type { StoreItem } from '#core/shell/store.ts';
  import { TONE } from '../lib/look';

  /** Das Symbol eines Eintrags: ein Bild (Server-Apps) oder ein getöntes Symbol. */
  let { item, size = 'md' }: { item: StoreItem; size?: 'sm' | 'md' | 'lg' | 'xl' } = $props();

  const Icon = $derived(iconOf(item.icon ?? (item.kind === 'server-app' ? 'Server' : 'Package')));
  /** Ein Bild, das nicht lädt (etwa ein Pfad im Portal von Libre Workspace), weicht dem Symbol. */
  let broken = $state(false);
  const box = $derived({ sm: 'size-9 rounded-lg', md: 'size-12 rounded-xl', lg: 'size-16 rounded-2xl', xl: 'size-20 rounded-3xl' }[size]);
  const glyph = $derived({ sm: 'size-4', md: 'size-6', lg: 'size-8', xl: 'size-10' }[size]);
</script>

<span
  class="relative flex shrink-0 items-center justify-center overflow-hidden ring-1 {box}"
  style="--tone: {TONE[item.kind]}; background: color-mix(in srgb, var(--tone) 14%, var(--card)); color: var(--tone); --tw-ring-color: color-mix(in srgb, var(--tone) 24%, transparent)"
  aria-hidden="true"
>
  {#if item.iconUrl && !broken}
    <img src={item.iconUrl} alt="" class="size-[70%] object-contain" loading="lazy" onerror={() => (broken = true)} />
  {:else}
    <Icon class={glyph} />
  {/if}
</span>
