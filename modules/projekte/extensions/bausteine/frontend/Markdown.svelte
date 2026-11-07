<script lang="ts">
  import { parseMarkdown, type Inline } from './logic';

  /**
   * „So erstellst du das“ als Markdown - Überschriften, Absätze, Listen, fett, kursiv, Code, Links.
   * Gezeichnet als Elemente aus `parseMarkdown`, nie als HTML: rohes HTML bleibt Text, Links nur über
   * `safeHref` (sonst bleibt nur der Text).
   */
  let { source }: { source: string } = $props();

  let blocks = $derived(parseMarkdown(source));
</script>

{#snippet line(parts: Inline[])}
  {#each parts as part, i (i)}
    {#if part.type === 'strong'}<strong>{part.text}</strong>
    {:else if part.type === 'em'}<em>{part.text}</em>
    {:else if part.type === 'code'}<code class="rounded bg-muted px-1 font-mono text-xs">{part.text}</code>
    {:else if part.type === 'link'}
      {#if part.href}<a href={part.href} target="_blank" rel="noopener noreferrer" class="underline underline-offset-2">{part.text}</a>{:else}{part.text}{/if}
    {:else}{part.text}{/if}
  {/each}
{/snippet}

<div class="space-y-2 text-sm leading-relaxed">
  {#each blocks as block, i (i)}
    {#if block.type === 'heading'}
      <p class="font-medium">{@render line(block.inline)}</p>
    {:else if block.type === 'list'}
      {#if block.ordered}
        <ol class="list-decimal space-y-0.5 pl-5">{#each block.items as item, n (n)}<li>{@render line(item)}</li>{/each}</ol>
      {:else}
        <ul class="list-disc space-y-0.5 pl-5">{#each block.items as item, n (n)}<li>{@render line(item)}</li>{/each}</ul>
      {/if}
    {:else}
      <p>{@render line(block.inline)}</p>
    {/if}
  {/each}
</div>
