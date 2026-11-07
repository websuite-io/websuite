<script lang="ts">
  import { Star } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /**
   * 1 bis 5 Sterne - als Gruppe von Optionsfeldern bedienbar (Tab hinein, Pfeile wählen, Leertaste setzt).
   * `readonly`: nur anzeigen, mit dem Wert als Text für Screenreader.
   */
  let { value = $bindable(0), readonly = false, label = '' }: { value?: number; readonly?: boolean; label?: string } = $props();

  const STARS = [1, 2, 3, 4, 5];

  function key(event: KeyboardEvent) {
    if (event.key === 'ArrowRight' || event.key === 'ArrowUp') value = Math.min(5, (value || 0) + 1);
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') value = Math.max(1, (value || 1) - 1);
    else return;
    event.preventDefault();
    (event.currentTarget as HTMLElement).querySelector<HTMLElement>(`[data-star="${value}"]`)?.focus();
  }
</script>

{#if readonly}
  <span class="inline-flex items-center gap-0.5" role="img" aria-label={t('tickets.zufriedenheit.stars', { n: value })}>
    {#each STARS as n (n)}
      <Star size={16} class={n <= value ? 'fill-primary text-primary' : 'text-muted-foreground'} aria-hidden="true" />
    {/each}
  </span>
{:else}
  <div class="inline-flex items-center gap-1" role="radiogroup" aria-label={label || t('tickets.zufriedenheit.title')} tabindex="-1" onkeydown={key}>
    {#each STARS as n (n)}
      <button
        type="button"
        role="radio"
        data-star={n}
        aria-checked={value === n}
        aria-label={t('tickets.zufriedenheit.stars', { n })}
        tabindex={value === n || (!value && n === 1) ? 0 : -1}
        class="rounded-md p-1 hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        onclick={() => (value = n)}
      >
        <Star size={28} class={n <= value ? 'fill-primary text-primary' : 'text-muted-foreground'} aria-hidden="true" />
      </button>
    {/each}
  </div>
{/if}
