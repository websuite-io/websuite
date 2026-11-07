<script lang="ts">
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { pieces, splitQuote } from '../lib/text';

  /**
   * Der Text einer Mail - als Text, nie als HTML. Links nur über `safeHref` (`pieces`), mit
   * `noopener noreferrer`; das Zitat am Ende eingeklappt.
   */
  let { text }: { text: string } = $props();
  let showQuote = $state(false);
  let parts = $derived(splitQuote(text));
</script>

{#snippet render(value: string)}
  {#each pieces(value) as piece, index (index)}
    {#if piece.href}
      <a href={piece.href} target="_blank" rel="noopener noreferrer nofollow" class="[overflow-wrap:anywhere] text-primary underline underline-offset-2">{piece.text}</a>
    {:else}{piece.text}{/if}
  {/each}
{/snippet}

<div class="space-y-2">
  <div class="text-sm leading-relaxed break-words whitespace-pre-wrap">{@render render(parts.body || t('mail.message.empty'))}</div>
  {#if parts.quote}
    <Button variant="link" size="sm" class="h-auto px-0 text-xs" onclick={() => (showQuote = !showQuote)}>
      {showQuote ? t('mail.message.hideQuote') : t('mail.message.showQuote')}
    </Button>
    {#if showQuote}
      <div class="border-l-2 pl-3 text-sm break-words whitespace-pre-wrap text-muted-foreground">{@render render(parts.quote)}</div>
    {/if}
  {/if}
</div>
