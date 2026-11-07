<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '#core/design/ui/collapsible/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ChevronDown } from '@lucide/svelte';
  import { splitArea, splitTitle, type ChangeItem } from './whatsNew.ts';

  /**
   * Die Zeilen „Neu in dieser Version“ - je Zeile eine kurze Überschrift mit der Art als Abzeichen,
   * darunter die Erklärung. Was nur das Backend betrifft, steht zugeklappt unter „Backend“ am Ende.
   * Im Fenster „Neu in …“ nach einem Update und im Store vor dem Update eines Moduls: derselbe
   * Text, dieselbe Form.
   */
  let { items }: { items: ChangeItem[] } = $props();

  const VARIANT = { new: 'default', changed: 'secondary', fixed: 'outline', security: 'destructive' } as const;
  const parts = $derived(splitArea(items));
  const rows = (list: ChangeItem[]) => list.map((item) => ({ kind: item.kind, ...splitTitle(item.text) }));
</script>

{#snippet list(entries: ChangeItem[])}
  <ul class="space-y-3 text-sm">
    {#each rows(entries) as row, i (i)}
      <li class="space-y-0.5">
        <div class="flex items-start gap-2">
          <Badge variant={VARIANT[row.kind] ?? 'outline'} class="mt-0.5 shrink-0">{t(`whatsnew.kind.${row.kind}`)}</Badge>
          <span class={row.title ? 'font-medium' : ''}>{row.title || row.text}</span>
        </div>
        {#if row.title && row.text}
          <p class="text-muted-foreground">{row.text}</p>
        {/if}
      </li>
    {/each}
  </ul>
{/snippet}

<div class="space-y-3">
  {#if parts.main.length}{@render list(parts.main)}{/if}
  {#if parts.backend.length}
    <Collapsible open={!parts.main.length}>
      {#snippet children()}
        <CollapsibleTrigger>
          {#snippet child({ props })}
            <button {...props} class="group flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground">
              <ChevronDown class="size-3.5 transition-transform group-data-[state=open]:rotate-180" />
              {t('whatsnew.backend', { count: parts.backend.length })}
            </button>
          {/snippet}
        </CollapsibleTrigger>
        <CollapsibleContent>
          {#snippet children()}
            <div class="pt-3">{@render list(parts.backend)}</div>
          {/snippet}
        </CollapsibleContent>
      {/snippet}
    </Collapsible>
  {/if}
</div>
