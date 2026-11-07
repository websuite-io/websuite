<script lang="ts">
  import { ChevronDown, ChevronUp, Search } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadText, type ConversationFile } from './api';
  import { highlight } from './logic';

  /**
   * Der Text eines Transkripts, durchsuchbar: Treffer mit `<mark>` - der Text bleibt Text (Svelte
   * setzt ihn als Text, nie als HTML). Pfeile springen von Treffer zu Treffer.
   */
  let { file, query = $bindable('') }: { file: ConversationFile; query?: string } = $props();

  let text = $state<string | null>(null);
  let box = $state<HTMLDivElement | null>(null);
  let current = $state(0);

  $effect(() => {
    void loadText(file.id)
      .then((found) => (text = found.text))
      .catch((e) => {
        text = '';
        toast.error((e as Error).message);
      });
  });

  const segments = $derived(highlight(text ?? '', query));
  const hits = $derived(segments.filter((s) => s.hit).length);

  $effect(() => {
    void query;
    current = 0;
  });

  function jump(by: number) {
    if (!hits || !box) return;
    current = (current + by + hits) % hits;
    box.querySelectorAll('mark')[current]?.scrollIntoView({ block: 'center', behavior: 'smooth' });
  }
</script>

<div class="space-y-3">
  <div class="flex items-center gap-2">
    <div class="relative flex-1">
      <Search size={14} class="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-muted-foreground" />
      <Input class="pl-8" placeholder={t('crm.gespraeche.transcript.search')} aria-label={t('crm.gespraeche.transcript.search')} bind:value={query}
        onkeydown={(e: KeyboardEvent) => e.key === 'Enter' && (e.preventDefault(), jump(e.shiftKey ? -1 : 1))} />
    </div>
    {#if query.trim()}
      <span class="text-xs whitespace-nowrap text-muted-foreground">{hits ? t('crm.gespraeche.transcript.hit', { current: current + 1, count: hits }) : t('crm.gespraeche.transcript.noHit')}</span>
      <Hint text={t('crm.gespraeche.transcript.previous')}>
        <Button variant="ghost" size="icon" disabled={!hits} onclick={() => jump(-1)} aria-label={t('crm.gespraeche.transcript.previous')}><ChevronUp size={16} /></Button>
      </Hint>
      <Hint text={t('crm.gespraeche.transcript.next')}>
        <Button variant="ghost" size="icon" disabled={!hits} onclick={() => jump(1)} aria-label={t('crm.gespraeche.transcript.next')}><ChevronDown size={16} /></Button>
      </Hint>
    {/if}
  </div>
  {#if text === null}
    <Skeleton class="h-32 w-full" />
  {:else if !text}
    <p class="text-sm text-muted-foreground">{t('crm.gespraeche.transcript.empty')}</p>
  {:else}
    <div bind:this={box} class="max-h-[28rem] overflow-y-auto rounded-md border bg-muted/40 p-3 text-sm leading-relaxed whitespace-pre-wrap">
      {#each segments as segment, i (i)}{#if segment.hit}<mark class="rounded-sm bg-warning-subtle text-warning-subtle-foreground">{segment.text}</mark>{:else}{segment.text}{/if}{/each}
    </div>
  {/if}
</div>
