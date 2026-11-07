<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Handle, Position, type NodeProps } from '@xyflow/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Flag, GitMerge, MessageSquareWarning, CircleOff, ArrowRight } from '@lucide/svelte';

  /** What the tree editor hands each node through `data`. */
  interface SectionNodeData {
    title: string;
    excerpt: string;
    isRoot: boolean;
    unreachable: boolean;
    openCount: number;
    /** How many answers lead here. Shown from two on, because that is the
     *  case the plain list cannot express: several routes, one passage. */
    incomingCount: number;
    /** Set when this passage hands over to another script. */
    linkTo: string | null;
  }

  let { data, selected }: NodeProps = $props();
  let section = $derived(data as unknown as SectionNodeData);
</script>

<!--
  Zwei Anschlüsse, eine Richtung: oben kommt das Gespräch hinein, unten geht es
  hinaus. Frühere Fassungen hatten vier - die Linien liefen dadurch seitlich
  ums Eck und kreuzten die Kästen.
-->
<Handle type="target" position={Position.Top} id="top" />

<!--
  Gezeichnet mit den Klassen der App statt eigener Farben: so folgt die Karte
  Hell, Dunkel und der Akzentfarbe wie jede andere Karte. Die Breite muss zu
  `NODE_WIDTH` in `treeLayout.ts` passen - das Layout rechnet damit.
-->
<div
  class="w-[260px] rounded-xl border bg-card px-3.5 py-3 text-left text-card-foreground shadow-sm transition-shadow
    {section.isRoot ? 'border-primary border-2 px-[13px] py-[11px]' : ''}
    {section.linkTo ? 'border-dashed border-primary/60 bg-primary/5' : ''}
    {section.unreachable ? 'border-dashed opacity-60' : ''}
    {selected ? 'ring-2 ring-primary ring-offset-2 ring-offset-background' : 'hover:shadow-md'}"
>
  <div class="flex items-start justify-between gap-2">
    <p class="min-w-0 truncate text-sm leading-5 font-semibold">{section.title}</p>
    {#if section.isRoot}
      <Badge class="shrink-0 gap-1"><Flag size={11} /> {t('scripts.c.tree.entry')}</Badge>
    {/if}
  </div>

  {#if section.linkTo}
    <p class="mt-1.5 flex items-center gap-1 text-xs font-medium text-primary">
      <ArrowRight size={12} /> {t('scripts.c.tree.continueWith', { script: section.linkTo })}
    </p>
  {:else if section.excerpt}
    <p class="mt-1.5 line-clamp-3 text-xs leading-[18px] text-muted-foreground">{section.excerpt}</p>
  {:else}
    <p class="mt-1.5 text-xs italic text-muted-foreground">{t('scripts.ui.nochKeinText')}</p>
  {/if}

  {#if section.incomingCount > 1 || section.unreachable || section.openCount > 0}
    <div class="mt-2 flex flex-wrap gap-1">
      {#if section.incomingCount > 1}
        <Badge variant="secondary" class="gap-1"><GitMerge size={11} /> {t('scripts.c.tree.incoming', { n: section.incomingCount })}</Badge>
      {/if}
      {#if section.unreachable}
        <Badge variant="destructive" class="gap-1"><CircleOff size={11} /> {t('scripts.ui.nichtErreichbar')}</Badge>
      {/if}
      {#if section.openCount > 0}
        <Badge variant="warning" class="gap-1"><MessageSquareWarning size={11} /> {t('scripts.c.tree.noted', { n: section.openCount })}</Badge>
      {/if}
    </div>
  {/if}
</div>

<Handle type="source" position={Position.Bottom} id="bottom" />
