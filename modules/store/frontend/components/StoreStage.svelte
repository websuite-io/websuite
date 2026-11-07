<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { STORE_KINDS, type SourcedItem } from '#core/shell/store.ts';
  import StoreIcon from './StoreIcon.svelte';
  import { TONE, actionLabel } from '../lib/look';

  /**
   * Die Bühne: hervorgehobene Pakete, eines nach dem anderen. Wechselt alle
   * acht Sekunden, hält an, solange die Maus darauf ist, und lässt sich mit den
   * Punkten wählen.
   */
  let { items, onopen }: { items: SourcedItem[]; onopen: (item: SourcedItem) => void } = $props();

  let index = $state(0);
  let paused = $state(false);
  const current = $derived(items[index % Math.max(items.length, 1)]);

  onMount(() => {
    const timer = setInterval(() => {
      if (!paused && items.length > 1) index = (index + 1) % items.length;
    }, 8000);
    return () => clearInterval(timer);
  });
</script>

{#if current}
  <section
    aria-roledescription={t('store.carousel')}
    aria-label={t('store.recommended')}
    class="relative overflow-hidden rounded-3xl border p-6 sm:p-8"
    style="--tone: {TONE[current.kind]}; background: linear-gradient(135deg, color-mix(in srgb, var(--tone) 18%, var(--card)) 0%, var(--card) 70%)"
    onmouseenter={() => (paused = true)}
    onmouseleave={() => (paused = false)}
  >
    <span class="pointer-events-none absolute -right-24 -bottom-32 size-96 rounded-full opacity-25 blur-3xl" style="background: var(--tone)" aria-hidden="true"></span>
    <span class="pointer-events-none absolute top-8 right-10 hidden opacity-[0.07] sm:block" aria-hidden="true">
      <StoreIcon item={current} size="xl" />
    </span>

    {#key current.key}
      <div class="relative flex flex-col gap-5 sm:flex-row sm:items-center animate-in fade-in-0 slide-in-from-bottom-2 duration-500">
        <StoreIcon item={current} size="lg" />
        <div class="min-w-0 flex-1 space-y-1.5">
          <p class="text-xs font-semibold tracking-wider uppercase" style="color: var(--tone)">
            {t('store.recommended')} · {t(STORE_KINDS[current.kind].labelKey)}
          </p>
          <h2 class="text-2xl font-bold tracking-tight sm:text-3xl">{current.label}</h2>
          <p class="max-w-xl text-muted-foreground">{current.summary}</p>
        </div>
        <button
          type="button"
          onclick={() => onopen(current)}
          class="self-start rounded-full px-5 py-2 text-sm font-semibold text-white shadow-sm transition-transform hover:scale-[1.03] sm:self-center"
          style="background: var(--tone)"
        >
          {current.state === 'available' ? t('store.stage.view') : actionLabel(current)}
        </button>
      </div>
    {/key}

    {#if items.length > 1}
      <div class="relative mt-6 flex gap-1.5" role="tablist" aria-label={t('store.recommended.choose')}>
        {#each items as entry, i (entry.key + entry.source)}
          <button
            type="button"
            role="tab"
            aria-selected={i === index}
            aria-label={entry.label}
            onclick={() => (index = i)}
            class="h-1.5 rounded-full transition-all {i === index ? 'w-6' : 'w-1.5 bg-foreground/20 hover:bg-foreground/40'}"
            style={i === index ? 'background: var(--tone)' : ''}
          ></button>
        {/each}
      </div>
    {/if}
  </section>
{/if}
