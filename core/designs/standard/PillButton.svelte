<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';

  /**
   * Ein Eintrag eines Umschalters - ohne eigene Fläche, nur Schrift: gewählt hell, sonst grau.
   * Die Hinterlegung legt `SelectionPill` im umgebenden `relative`-Behälter dahinter und lässt sie
   * gleiten (`aria-pressed`). Für Reihen wie „Alle · Offen · Läuft“ oder „Notiz · E-Mail“.
   */
  let { pressed, children, class: klasse = '', ...rest }: { pressed: boolean; children: Snippet } & HTMLButtonAttributes = $props();
</script>

<button
  type="button"
  aria-pressed={pressed}
  class="relative inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full px-3 text-sm font-medium whitespace-nowrap transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0 {pressed
    ? 'text-foreground'
    : 'text-muted-foreground hover:text-foreground'} {klasse}"
  {...rest}
>
  {@render children()}
</button>
