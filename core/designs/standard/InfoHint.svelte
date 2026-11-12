<script lang="ts">
  import { Info } from '@lucide/svelte';
  import Hint from '#design/Hint.svelte';

  /**
   * Ein ⓘ, das seine Erklärung erst beim Überfahren (oder Fokus) zeigt - neben
   * einem Feldnamen oder einer Überschrift. Statt eines Absatzes darunter: die
   * Seite soll sich ohne Lesen bedienen lassen, die Erklärung ist da, wenn man
   * sie sucht.
   */
  interface Props {
    text: string;
    side?: 'bottom' | 'top' | 'left' | 'right';
  }

  let { text, side = 'top' }: Props = $props();
</script>

<Hint {text} delay={150} {side}>
  <span class="inline-flex cursor-help text-muted-foreground/60 transition-colors hover:text-foreground" role="img" aria-label={text}>
    <Info size={14} />
  </span>
</Hint>
