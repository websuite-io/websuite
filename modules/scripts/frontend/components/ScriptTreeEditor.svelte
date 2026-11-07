<script lang="ts">
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import {
    SvelteFlow, Background, BackgroundVariant, Controls, MiniMap, MarkerType,
    type Node, type Edge, type NodeTypes, type EdgeTypes, type Connection
  } from '@xyflow/svelte';
  import '@xyflow/svelte/dist/style.css';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { theme } from '#core/design/theme.ts';
  import { Plus, Flag, MessageSquareWarning, Link2, LayoutGrid, GitMerge, GitBranch, Info } from '@lucide/svelte';
  import { sectionName, type ScriptSection, type ScriptBranch, type ScriptOpenAnswer } from '#modules/scripts/frontend/types.ts';
  import { buildTree, unreachableSections } from '#modules/scripts/frontend/lib/scriptTree.ts';
  import { countVariants, formatVariantCount } from '#modules/scripts/frontend/lib/variants.ts';
  import { computeLayout, layoutTree, groupBranches } from '#modules/scripts/frontend/lib/treeLayout.ts';
  import ScriptTreeBranchEdge from './ScriptTreeBranchEdge.svelte';
  import ScriptTreeSectionNode from './ScriptTreeSectionNode.svelte';
  import ScriptTreeStartView from './ScriptTreeStartView.svelte';

  interface Props {
    sections: ScriptSection[];
    branches: ScriptBranch[];
    openAnswers: ScriptOpenAnswer[];
    rootId: string | null;
    /** The other scripts, for naming a handover on its node. */
    scriptTitles: { id: string; title: string }[];
    /**
     * Shows the graph without letting anything be changed - what the import
     * preview needs, so the same drawing serves both jobs rather than a
     * second, subtly different one being written for it.
     */
    readonly?: boolean;
    /** Without a position: the new passage is placed by the layout below the
     *  rest, rather than landing on top of whatever sits in the corner. */
    onAddSection: () => void;
    onEditSection: (sectionId: string) => void;
    onMoveSection: (sectionId: string, x: number, y: number) => void;
    /** Returns the new branch's id, so its answer can be typed in right away. */
    onConnect: (
      fromId: string,
      toId: string,
      handles: { from: string | null; to: string | null }
    ) => Promise<string | null>;
    /** Writes the computed positions of every passage in one go. */
    onLayout: (positions: { id: string; x: number; y: number }[]) => void;
    onRenameBranch: (branchId: string, label: string) => void;
    onDeleteBranch: (branchId: string) => void;
    onSetRoot: (sectionId: string) => void;
    /** Connects the passages in their current order - the way to turn an
     *  existing linear script into something you can then branch. */
    onChainSections: () => void;
  }

  let {
    sections, branches, openAnswers, rootId, scriptTitles, readonly = false,
    onAddSection, onEditSection, onMoveSection, onConnect, onLayout,
    onRenameBranch, onDeleteBranch, onSetRoot, onChainSections
  }: Props = $props();

  let tree = $derived(buildTree({ root_section_id: rootId }, sections, branches));
  let unreachable = $derived(unreachableSections(tree));
  /** Wie viele Gesprächsverläufe der Baum hat - ändert sich mit jeder Verbindung. */
  let variantCount = $derived(countVariants(tree));

  /** Which answer is open for editing. One at a time, so the state belongs
   *  here rather than in each edge - clicking a second answer closes the first. */
  let editingBranchId = $state<string | null>(null);

  let openCount = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const a of openAnswers) {
      counts.set(a.from_section_id, (counts.get(a.from_section_id) ?? 0) + 1);
    }
    return counts;
  });

  /** How many answers lead into each passage - two or more is the whole
   *  point of a graph over a list, so the node says so. */
  let incomingCount = $derived.by(() => {
    const counts = new Map<string, number>();
    for (const branch of branches) {
      counts.set(branch.to_section_id, (counts.get(branch.to_section_id) ?? 0) + 1);
    }
    return counts;
  });

  /** Positions for passages that have never been dragged. The same layered
   *  arrangement the "Anordnen" button writes, so an untouched script already
   *  opens in a readable shape instead of a pile in the corner. */
  let computed = $derived(
    computeLayout({ sections, branches, rootId: tree.rootId })
  );

  let titleById = $derived(new Map(scriptTitles.map((entry) => [entry.id, entry.title])));

  const nodeTypes: NodeTypes = { section: ScriptTreeSectionNode };
  const edgeTypes: EdgeTypes = { branch: ScriptTreeBranchEdge };

  let nodes = $derived<Node[]>(
    sections.map((section, index) => {
      const text = section.section_text.trim();
      return {
        id: section.id,
        position:
          section.pos_x != null && section.pos_y != null
            ? { x: section.pos_x, y: section.pos_y }
            : (computed.nodes.get(section.id) ?? { x: 0, y: index * 160 }),
        type: 'section',
        data: {
          title: sectionName(section, index),
          excerpt: text.length > 120 ? `${text.slice(0, 120)}…` : text,
          isRoot: section.id === tree.rootId,
          unreachable: unreachable.has(section.id),
          openCount: openCount.get(section.id) ?? 0,
          incomingCount: incomingCount.get(section.id) ?? 0,
          linkTo: section.links_to_script_id
            ? (titleById.get(section.links_to_script_id) ?? t('scripts.c.tree.otherScript'))
            : null
        }
      };
    })
  );

  /** Wo der Einstieg liegt - dort beginnt die Ansicht (`ScriptTreeStartView`). */
  let rootPosition = $derived(nodes.find((node) => node.id === tree.rootId)?.position ?? null);

  /** Steht ein Abschnitt dort, wo das Layout ihn hinsetzen würde? Nur dann
   *  passt dessen Linienführung - nach dem Verschieben von Hand nicht mehr. */
  function atLayout(id: string): boolean {
    const now = nodes.find((node) => node.id === id)?.position;
    const planned = computed.nodes.get(id);
    return !!now && !!planned && Math.abs(now.x - planned.x) < 2 && Math.abs(now.y - planned.y) < 2;
  }

  /** Antworten zwischen denselben zwei Kästen - „Agentur", „inhouse", „läuft gut"
   *  führen alle zur Skala-Technik - sind eine Linie mit einem Etikett, das sie
   *  alle trägt. Der Schlüssel ist derselbe wie im Layout. */
  let groups = $derived(groupBranches(branches, new Set(sections.map((s) => s.id))));
  let branchById = $derived(new Map(branches.map((b) => [b.id, b])));

  let edges = $derived<Edge[]>(
    groups.map((group) => ({
      id: group.id,
      source: group.from,
      target: group.to,
      // Immer unten heraus, oben hinein: eine Richtung, ein Bild. Gespeicherte
      // Griffe von früher (links/rechts) ließen die Linien seitlich ums Eck laufen.
      sourceHandle: 'bottom',
      targetHandle: 'top',
      type: 'branch',
      // Die Richtung einer Antwort gehört ins Bild, nicht nur in die Seite des
      // Griffs. `var()` geht hier, weil die Spitze die Farbe als Inline-Stil setzt.
      markerEnd: { type: MarkerType.ArrowClosed, width: 14, height: 14, color: 'var(--muted-foreground)' },
      // Die eigene Linie zeichnet die Antworten als Felder zum Bearbeiten, daher
      // reisen Etikett und Handler in `data` statt im eingebauten `label`.
      data: {
        answers: group.branchIds.flatMap((id) => {
          const branch = branchById.get(id);
          return branch ? [{ id, label: branch.label, outcome: branch.outcome ?? null }] : [];
        }),
        route:
          atLayout(group.from) && atLayout(group.to) ? (computed.edges.get(group.id) ?? null) : null,
        readonly,
        editingId: readonly ? null : editingBranchId,
        onStartEdit: (id: string) => (editingBranchId = id),
        onRename: (id: string, label: string) => {
          editingBranchId = null;
          onRenameBranch(id, label);
        },
        onDelete: (id: string) => {
          editingBranchId = null;
          onDeleteBranch(id);
        },
        onCancel: () => (editingBranchId = null)
      },
      animated: false
    }))
  );

  async function handleConnect(connection: Connection) {
    if (!connection.source || !connection.target) return;
    const branchId = await onConnect(connection.source, connection.target, {
      from: connection.sourceHandle ?? null,
      to: connection.targetHandle ?? null
    });
    // Straight into the field: a new branch without an answer is useless, and
    // this way the answer is typed where the connection was just drawn.
    if (branchId) editingBranchId = branchId;
  }

  function handleLayout() {
    onLayout(
      [...layoutTree({ sections, branches, rootId: tree.rootId })].map(([id, position]) => ({
        id,
        x: position.x,
        y: position.y
      }))
    );
  }
</script>

<div class="space-y-2">
  {#if !readonly}
  <div class="flex flex-wrap items-center gap-2">
    <Button size="sm" variant="outline" onclick={() => onAddSection()}>
      <Plus size={16} class="mr-1.5" />{t('scripts.c.tree.addSection')}
    </Button>
    {#if branches.length === 0 && sections.length > 1}
      <Button size="sm" variant="outline" onclick={onChainSections}>
        <Link2 size={16} class="mr-1.5" />{t('scripts.ui.derReiheNachVerbinden')}
      </Button>
    {/if}
    {#if sections.length > 1}
      <Button size="sm" variant="outline" onclick={handleLayout}>
        <LayoutGrid size={16} class="mr-1.5" />{t('scripts.c.tree.arrange')}
      </Button>
    {/if}
    <!-- Die Bedienung steht im Hinweis statt als Zeile daneben: sie wird einmal
         gelesen und danach nur noch gebraucht, wenn man sie vergessen hat. -->
    <Hint text={t('scripts.c.tree.usageHint')}>
      <span class="inline-flex items-center gap-1 text-xs text-muted-foreground">
        <Info size={14} /> {t('scripts.c.tree.usage')}
      </span>
    </Hint>
  </div>
  {/if}

  <!-- So hoch wie der Platz unter der Werkzeugzeile, aber nie winzig. -->
  <div class="tree-canvas h-[calc(100vh-15rem)] min-h-[28rem] w-full overflow-hidden rounded-xl border bg-muted/30">
    <SvelteFlow
      {nodes}
      {edges}
      {nodeTypes}
      {edgeTypes}
      colorMode={$theme}
      fitView={!rootPosition}
      fitViewOptions={{ padding: 0.12, maxZoom: 1 }}
      minZoom={0.15}
      maxZoom={1.6}
      proOptions={{ hideAttribution: true }}
      nodesDraggable={!readonly}
      nodesConnectable={!readonly}
      elementsSelectable={!readonly}
      onconnect={handleConnect}
      onnodeclick={({ node }: { node: Node }) => !readonly && onEditSection(node.id)}
      onnodedragstop={({ targetNode }: { targetNode: Node | null }) =>
        targetNode && onMoveSection(targetNode.id, targetNode.position.x, targetNode.position.y)}
      onedgeclick={({ edge }: { edge: Edge }) => {
        // Bei mehreren Antworten wählt man die Zeile im Etikett selbst.
        const first = groups.find((g) => g.id === edge.id)?.branchIds;
        if (!readonly && first?.length === 1) editingBranchId = first[0];
      }}
    >
      <ScriptTreeStartView root={rootPosition} />
      <Background variant={BackgroundVariant.Dots} gap={22} size={1.4} patternColor="var(--border)" />
      <Controls showLock={false} fitViewOptions={{ padding: 0.08 }} />
      {#if sections.length >= 6}
        <MiniMap
          width={160}
          height={110}
          pannable
          zoomable
          bgColor="var(--card)"
          nodeColor="var(--muted)"
          nodeStrokeColor="var(--border)"
          nodeBorderRadius={6}
          maskColor="color-mix(in oklch, var(--background) 65%, transparent)"
        />
      {/if}
    </SvelteFlow>
  </div>

  <div class="flex flex-wrap gap-4 text-xs text-muted-foreground">
    <Hint text={t('scripts.c.tree.variantsHint')}>
      <span class="inline-flex items-center gap-1.5 font-medium text-foreground">
        <GitBranch size={12} class="text-primary" />
        {formatVariantCount(variantCount, { locale: language.locale, over: (n) => t('scripts.lib.variantsOver', { n }) })}
        {variantCount.count === 1 && !variantCount.capped ? t('scripts.ui.gespraechsverlauf') : t('scripts.ui.gespraechsverlaeufe')}
      </span>
    </Hint>
    <span class="inline-flex items-center gap-1.5">
      <Flag size={12} class="text-primary" /> {t('scripts.c.tree.entry')}
    </span>
    {#if [...incomingCount.values()].some((n) => n > 1)}
      <span class="inline-flex items-center gap-1.5">
        <GitMerge size={12} /> {t('scripts.ui.mehrereWegeFuehrenZumSelben')}
      </span>
    {/if}
    {#if unreachable.size > 0}
      <span class="inline-flex items-center gap-1.5">
        <span class="h-3 w-3 rounded border border-dashed border-muted-foreground"></span>
        {t('scripts.c.tree.unreachable', { n: unreachable.size })}
      </span>
    {/if}
    {#if openAnswers.length > 0}
      <span class="inline-flex items-center gap-1.5 text-warning-subtle-foreground">
        <MessageSquareWarning size={12} />
        {t(openAnswers.length === 1 ? 'scripts.c.tree.openAnswers.one' : 'scripts.c.tree.openAnswers.other', { n: openAnswers.length })}
      </span>
    {/if}
  </div>
</div>

<style>
  /*
    Die Bibliothek malt mit eigener Palette. Das hier sind ihre dokumentierten
    Theme-Variablen, auf die Tokens der App gelegt.

    `var(--token)` statt `hsl(var(--token))`: seit die Tokens volle oklch-Farben
    sind, ergab die alte Schreibweise `hsl(oklch(…))` - ungültig, die Eigenschaft
    fiel weg. Daher kamen unsichtbare Linien und die schwarze Minikarte.
  */
  .tree-canvas :global(.svelte-flow) {
    --xy-background-color: transparent;

    --xy-edge-stroke: var(--muted-foreground);
    --xy-edge-stroke-width: 1.5;
    --xy-edge-stroke-selected: var(--primary);
    --xy-connectionline-stroke: var(--primary);
    --xy-connectionline-stroke-width: 2;

    --xy-handle-background-color: var(--background);
    --xy-handle-border-color: var(--muted-foreground);

    --xy-controls-button-background-color: var(--card);
    --xy-controls-button-background-color-hover: var(--accent);
    --xy-controls-button-color: var(--card-foreground);
    --xy-controls-button-color-hover: var(--accent-foreground);
    --xy-controls-button-border-color: var(--border);
    --xy-controls-box-shadow: 0 1px 3px color-mix(in oklch, var(--foreground) 10%, transparent);

    --xy-minimap-background-color: var(--card);
    --xy-minimap-mask-background-color: color-mix(in oklch, var(--background) 65%, transparent);

    --xy-attribution-background-color: transparent;
  }

  /* Die Kästen sind eigene Komponenten - der Rahmen der Bibliothek käme sonst
     als zweiter Rand darum. Auswahl zeichnet der Kasten selbst. */
  .tree-canvas :global(.svelte-flow__node-section) {
    padding: 0;
    border: 0;
    border-radius: 10px;
    background: transparent;
    width: auto;
    box-shadow: none;
  }

  .tree-canvas :global(.svelte-flow__edge:hover .svelte-flow__edge-path) {
    stroke: var(--primary);
  }

  /* Griffe: unauffällig, bis man über den Kasten fährt - dort will man ziehen. */
  .tree-canvas :global(.svelte-flow__handle) {
    width: 10px;
    height: 10px;
    border-width: 2px;
    opacity: 0;
    transition: opacity 120ms;
  }

  .tree-canvas :global(.svelte-flow__node:hover .svelte-flow__handle),
  .tree-canvas :global(.svelte-flow__node.selected .svelte-flow__handle),
  .tree-canvas :global(.svelte-flow.connecting .svelte-flow__handle) {
    opacity: 1;
  }

  .tree-canvas :global(.svelte-flow__handle:hover) {
    background: var(--primary);
    border-color: var(--primary);
    box-shadow: 0 0 0 3px color-mix(in oklch, var(--primary) 25%, transparent);
  }

  .tree-canvas :global(.svelte-flow__controls) {
    border-radius: 8px;
    overflow: hidden;
  }

  .tree-canvas :global(.svelte-flow__minimap) {
    border: 1px solid var(--border);
    border-radius: 8px;
    overflow: hidden;
  }

  /* The label wrapper's own padding would cut into the round chip inside it. */
  .tree-canvas :global(.svelte-flow__edge-label) {
    padding: 0;
    background: transparent;
  }
</style>
