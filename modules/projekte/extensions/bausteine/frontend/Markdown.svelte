<script lang="ts">
  import { fromMarkdown } from '#core/editor/markdown.ts';
  import BlockView from '#core/editor/BlockView.svelte';

  /**
   * „So erstellst du das“ als Markdown - gelesen und gezeichnet vom Blockeditor des Core (`fromMarkdown`,
   * `BlockView`): Überschriften, Absätze, Listen, Zitate, fett, kursiv, Code, Links. Nie HTML: rohes HTML
   * bleibt Text, Links nur über `safeHref`.
   */
  let { source }: { source: string } = $props();

  let doc = $derived(fromMarkdown(source));
</script>

<BlockView {doc} />
