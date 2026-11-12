<script lang="ts">
  /**
   * Die Blockpalette neben dem Editor: Suche, Gruppen, Kacheln. Eine Kachel **zieht** man an eine Stelle im
   * Editor (`DRAG_TYPE`) oder **klickt** sie - dann fügt `oninsert` sie an der Cursorstelle ein (am Handy der
   * einzige Weg). Angeboten wird dasselbe wie im `/`-Menü (`offeredBlocks`).
   *
   * ```svelte
   * <BlockEditor bind:this={editor} bind:doc {media} />
   * <BlockPalette {media} oninsert={(block) => editor.insert(block)} />
   * ```
   */
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Input } from '#design/ui/input/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { ChevronDown } from '@lucide/svelte';
  import { DRAG_TYPE, blockKey, matchBlocks, offeredBlocks, type BlockCategory, type RegisteredBlock } from './blocks.ts';
  import type { MediaAdapter } from './media.ts';

  interface Props {
    /** Welche Arten; ohne Angabe alle - wie beim Editor. */
    blocks?: string[];
    /** Die Ablage des Editors; ohne sie keine Medienblöcke. */
    media?: MediaAdapter;
    oninsert: (block: RegisteredBlock) => void;
  }

  let { blocks: allowed, media, oninsert }: Props = $props();

  const GROUPS: { category: BlockCategory; title: string }[] = [
    { category: 'text', title: 'editor.group.text' },
    { category: 'media', title: 'editor.group.media' },
    { category: 'other', title: 'editor.group.other' }
  ];

  let query = $state('');
  let closed = $state<Record<string, boolean>>({});

  const offer = $derived(offeredBlocks(modules.blocks, allowed, Boolean(media)));
  const shown = $derived(query.trim() ? matchBlocks(offer, query, t) : offer);
  const groups = $derived(
    GROUPS.map((group) => ({ ...group, blocks: shown.filter((block) => block.category === group.category) })).filter((group) => group.blocks.length)
  );

  function ondragstart(event: DragEvent, block: RegisteredBlock) {
    if (!event.dataTransfer) return;
    event.dataTransfer.setData(DRAG_TYPE, blockKey(block));
    event.dataTransfer.setData('text/plain', t(block.title));
    event.dataTransfer.effectAllowed = 'copy';
  }
</script>

<div class="space-y-4" data-block-palette>
  <Input type="search" bind:value={query} placeholder={t('editor.palette.search')} aria-label={t('editor.palette.search')} />

  {#each groups as group (group.category)}
    {@const open = !closed[group.category] || Boolean(query.trim())}
    <section class="space-y-2">
      <button
        type="button"
        class="flex w-full items-center justify-between rounded-md text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-expanded={open}
        onclick={() => (closed[group.category] = open)}
      >
        {t(group.title)}
        <ChevronDown class="size-4 text-muted-foreground transition-transform {open ? 'rotate-180' : ''}" />
      </button>
      {#if open}
        <div class="grid grid-cols-2 gap-2">
          {#each group.blocks as block (blockKey(block))}
            {@const Icon = icon(block.icon)}
            <button
              type="button"
              draggable="true"
              data-palette-block={blockKey(block)}
              class="flex cursor-grab flex-col items-center gap-2 rounded-md border bg-muted/40 p-3 text-center text-xs font-medium outline-none transition-colors hover:bg-accent hover:text-accent-foreground focus-visible:ring-2 focus-visible:ring-ring active:cursor-grabbing"
              ondragstart={(event) => ondragstart(event, block)}
              onclick={() => oninsert(block)}
            >
              <Icon class="size-6 text-muted-foreground" />
              <span class="leading-tight">{t(block.title)}</span>
            </button>
          {/each}
        </div>
      {/if}
    </section>
  {:else}
    <p class="text-sm text-muted-foreground">{t('editor.menuEmpty')}</p>
  {/each}
</div>
