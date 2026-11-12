<script lang="ts">
  /**
   * Ein Dokument des Blockeditors zum Lesen - ohne den Editor zu laden. Gezeichnet aus dem gespeicherten JSON;
   * Blöcke eines Moduls über dessen `view`, unbekannte (Modul aus) als Platzhalter.
   */
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { safeHref } from '#core/design/safeHref.ts';
  import { buttonVariants } from '#design/ui/button/index.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { Check, FileText } from '@lucide/svelte';
  import * as Attachment from '#design/ui/attachment/index.ts';
  import Spans from './Spans.svelte';
  import type { MediaAdapter } from './media.ts';
  import { listNumber } from './ops.ts';
  import { upgrade, type BlockDoc } from './schema.ts';

  let { doc, media }: { doc: BlockDoc | unknown; media?: MediaAdapter } = $props();

  const current = $derived(upgrade(doc));
  const registered = $derived(new Map(modules.blocks.map((block) => [block.type, block])));
  const heading = ['', 'text-2xl font-bold tracking-tight', 'text-lg font-semibold tracking-tight', 'text-sm font-semibold'];
  const mediaUrl = (id: unknown) => (media && typeof id === 'string' && id ? media.url(id) : undefined);
</script>

<div class="space-y-2 text-sm leading-relaxed" data-block-view>
  {#each current.content as block, index (block.id)}
    {@const attrs = block.attrs ?? {}}
    {#if block.type === 'paragraph'}
      <p class="whitespace-pre-wrap"><Spans spans={block.text} /></p>
    {:else if block.type === 'heading'}
      {@const level = Number(attrs.level) || 2}
      <svelte:element this={`h${Math.min(3, Math.max(1, level)) + 1}`} class="{heading[Math.min(3, Math.max(1, level))]} pt-2"><Spans spans={block.text} /></svelte:element>
    {:else if block.type === 'bullet' || block.type === 'numbered'}
      <div class="flex gap-2 whitespace-pre-wrap">
        <span class="w-5 shrink-0 text-right text-muted-foreground" aria-hidden="true">{block.type === 'bullet' ? '•' : `${listNumber(current, index)}.`}</span>
        <span><Spans spans={block.text} /></span>
      </div>
    {:else if block.type === 'todo'}
      <div class="flex items-start gap-2 whitespace-pre-wrap">
        <span class="mt-0.5 grid size-4 shrink-0 place-items-center rounded border {attrs.checked ? 'border-primary bg-primary text-primary-foreground' : ''}" role="img" aria-label={attrs.checked ? t('editor.checked') : ''}>
          {#if attrs.checked}<Check class="size-3" />{/if}
        </span>
        <span class={attrs.checked ? 'text-muted-foreground line-through' : ''}><Spans spans={block.text} /></span>
      </div>
    {:else if block.type === 'quote'}
      <blockquote class="whitespace-pre-wrap {attrs.variant === 'quote' || !attrs.variant ? 'border-l-2 pl-3 text-muted-foreground' : 'rounded-md border bg-muted/40 p-3'}"><Spans spans={block.text} /></blockquote>
    {:else if block.type === 'divider'}
      <hr class="my-4" />
    {:else if block.type === 'button'}
      {#if safeHref(attrs.href as string)}
        <a href={safeHref(attrs.href as string)} class={buttonVariants({ variant: 'outline' })} rel="noopener noreferrer"><Spans spans={block.text} /></a>
      {/if}
    {:else if block.type === 'image' && mediaUrl(attrs.media)}
      <img src={mediaUrl(attrs.media)} alt={String(attrs.alt ?? '')} class="max-w-full rounded-md border" loading="lazy" />
    {:else if block.type === 'video' && mediaUrl(attrs.media)}
      <!-- svelte-ignore a11y_media_has_caption -->
      <video src={mediaUrl(attrs.media)} poster={mediaUrl(attrs.poster)} controls preload="metadata" class="max-w-full rounded-md border">
        {#if mediaUrl(attrs.captions)}<track kind="captions" src={mediaUrl(attrs.captions)} default />{/if}
      </video>
    {:else if block.type === 'audio' && mediaUrl(attrs.media)}
      <audio src={mediaUrl(attrs.media)} controls preload="metadata" class="w-full"></audio>
    {:else if block.type === 'file' && mediaUrl(attrs.media)}
      <Attachment.Root size="sm" class="max-w-full">
        <Attachment.Media variant="icon"><FileText /></Attachment.Media>
        <Attachment.Content>
          <Attachment.Title class="max-w-64 truncate">{String(attrs.name || t('editor.block.file'))}</Attachment.Title>
        </Attachment.Content>
        <Attachment.Trigger aria-label={t('editor.file', { name: String(attrs.name || t('editor.block.file')) })}>
          {#snippet child({ props })}
            <a href={mediaUrl(attrs.media)} download={String(attrs.name || '') || true} {...props}></a>
          {/snippet}
        </Attachment.Trigger>
      </Attachment.Root>
    {:else if registered.get(block.type)?.view}
      {#await registered.get(block.type)!.view!() then loaded}
        <loaded.default {block} readonly={true} />
      {/await}
    {:else if registered.get(block.type)?.text}
      <p class="whitespace-pre-wrap"><Spans spans={block.text} /></p>
    {:else if !registered.has(block.type) && !['image', 'video', 'audio', 'file'].includes(block.type)}
      <p class="rounded-md border border-dashed bg-card p-3 text-xs text-muted-foreground">{t('editor.unknown')}</p>
    {/if}
  {/each}
</div>
