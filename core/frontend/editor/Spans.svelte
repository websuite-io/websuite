<script lang="ts">
  /**
   * Text eines Blocks mit Marken - als Elemente, nie als HTML. Links nur durch `safeHref` (der Server prüft
   * sie beim Speichern schon, hier noch einmal für gespeicherte Altlasten). Mit `links={false}` (Vorschau im
   * Editor) sehen Links nur so aus - nichts zum Fokussieren oder Folgen.
   */
  import { safeHref } from '#core/design/safeHref.ts';
  import type { Span } from './schema.ts';

  let { spans = [], links = true }: { spans?: Span[]; links?: boolean } = $props();
</script>

{#snippet piece(span: Span, marks: string[])}
  {#if marks[0] === 'link' && safeHref(span.href) && !links}
    <span class="text-primary underline underline-offset-2">{@render piece(span, marks.slice(1))}</span>
  {:else if marks[0] === 'link' && safeHref(span.href)}
    <a href={safeHref(span.href)} class="text-primary underline underline-offset-2" rel="noopener noreferrer">{@render piece(span, marks.slice(1))}</a>
  {:else if marks[0] === 'link'}
    {@render piece(span, marks.slice(1))}
  {:else if marks[0] === 'bold'}
    <strong class="font-semibold">{@render piece(span, marks.slice(1))}</strong>
  {:else if marks[0] === 'italic'}
    <em>{@render piece(span, marks.slice(1))}</em>
  {:else if marks[0] === 'code'}
    <code class="rounded bg-muted px-1 py-0.5 font-mono text-[0.9em]">{@render piece(span, marks.slice(1))}</code>
  {:else}{span.text}{/if}
{/snippet}

{#each spans as span, i (i)}{@render piece(span, ['link', 'bold', 'italic', 'code'].filter((mark) => span.marks?.includes(mark as never)))}{/each}
