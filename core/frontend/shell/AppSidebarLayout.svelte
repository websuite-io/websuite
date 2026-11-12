<script lang="ts">
  import { setContext, type Snippet } from 'svelte';
  import { mergeProps } from 'bits-ui';
  import SelectionPill from '#design/SelectionPill.svelte';
  import { ChevronLeft } from '@lucide/svelte';
  import EdgeSidebar from './EdgeSidebar.svelte';
  import SideList from './SideList.svelte';
  import SidebarToggle from './SidebarToggle.svelte';
  import { sidebar } from './sidebarState.svelte';
  import { keyIndex, type SideGroup, type SideItem } from './sideList';
  import { focusSideItem, moveSideItem, sideAnnouncement } from './sideActions.svelte.ts';
  import SideItemMenu from './SideItemMenu.svelte';
  import SideRename from './SideRename.svelte';
  import { IN_APP_LAYOUT } from '#core/design/layoutContext.ts';

  /**
   * Der Rahmen einer App mit mehreren Seiten - aufgebaut wie die Einstellungen:
   * links am Rand des Bildschirms Titel und Seitenleiste (`EdgeSidebar`), rechts der Inhalt.
   *
   * Was früher als Reiter in der Kopfzeile stand, steht hier: jede App ordnet
   * ihre Seiten selbst, mit Symbolen und, wo es hilft, in Gruppen. Am Handy
   * wird die Leiste zu einer Reihe zum Wischen über dem Inhalt.
   *
   * Menü je Eintrag, Umbenennen und Sortieren (Core 1.3.8): `SideItem.menu`/`onrename` und
   * `SideGroup.onreorder` - in der Leiste mit ⋯-Knopf und Ziehen (`SideList`), in der Reihe am
   * Handy über langes Tippen.
   *
   * `breakpoint`: ab wann die Leiste links steht. `lg` für Seiten, deren
   * Bedienleiste darunter am unteren Rand klebt (die Sprechübung).
   */
  interface Props {
    title: string;
    /** Ein Schritt zurück, etwa von einem Skript zu allen Skripten. */
    back?: { label: string; href: string };
    groups: SideGroup[];
    activeId?: string | null;
    breakpoint?: 'md' | 'lg';
    /** Unter dem Titel, klein - etwa Version und Abzeichen. */
    meta?: Snippet;
    /** Statt des Titels, wenn er etwas kann (bearbeiten). */
    heading?: Snippet;
    /**
     * Unten in der Leiste, etwa eine Karte „Ihr Ansprechpartner“ (Kunden-Portal). Eingeklappt
     * ausgeblendet; am Handy steht es am Ende der Seite, unter dem Inhalt.
     */
    footer?: Snippet;
    children: Snippet;
  }

  let { title, back, groups, activeId = null, breakpoint = 'md', meta, heading, footer, children }: Props = $props();

  // Die Seiten darin bringen ihr `PageShell` mit; der Rand kommt schon von hier.
  setContext(IN_APP_LAYOUT, true);

  /** Die Reihe am Handy - mit Stelle und Gruppe, damit Verschieben auch dort geht. */
  const flat = $derived(
    groups.flatMap((g) => g.items.map((item, index) => ({ item, index, count: g.items.length, onreorder: g.onreorder })))
  );
  let pillList = $state<HTMLUListElement | null>(null);
  let renaming = $state<string | null>(null);

  function pillMove(item: SideItem, from: number, to: number, count: number, onreorder?: (from: number, to: number) => void) {
    if (onreorder) void moveSideItem(item, from, to, count, onreorder, pillList);
  }

  function pillKey(event: KeyboardEvent, row: (typeof flat)[number]) {
    if (event.key === 'F2' && row.item.onrename) {
      event.preventDefault();
      renaming = row.item.id;
    } else if (event.altKey && row.onreorder) {
      const to = keyIndex(event.key, row.index, row.count);
      if (to !== null) {
        event.preventDefault();
        pillMove(row.item, row.index, to, row.count, row.onreorder);
      }
    }
  }

  /** Was eingeklappt ausblendet, aber seinen Platz behält - sonst rutschen die Symbole nach oben. */
  const fade = $derived(`transition-opacity duration-200 motion-reduce:transition-none ${sidebar.collapsed ? 'opacity-0 pointer-events-none' : ''}`);
</script>

<!-- Ansage nach dem Verschieben (Leiste und Reihe am Handy teilen sie). -->
{#if groups.some((g) => g.onreorder)}<p class="sr-only" aria-live="polite">{sideAnnouncement.text}</p>{/if}

<EdgeSidebar {breakpoint}>
  {#snippet aside()}
    <div class="space-y-4">
      <div class="space-y-1">
        {#if back}
          <a href={back.href} inert={sidebar.collapsed} class="-ml-1 inline-flex items-center gap-0.5 text-sm text-muted-foreground hover:text-foreground {fade}">
            <ChevronLeft size={16} />{back.label}
          </a>
        {/if}
        <div class="flex items-center gap-1">
          <SidebarToggle />
          <div class="min-w-0 flex-1 {fade}" inert={sidebar.collapsed}>
            {#if heading}{@render heading()}{:else}
              <h1 class="truncate text-2xl font-bold tracking-tight">{title}</h1>
            {/if}
          </div>
        </div>
        {#if meta}<div inert={sidebar.collapsed} class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground {fade}">{@render meta()}</div>{/if}
      </div>
      <!-- Eine Navigation für alle Gruppen, die Gruppen darin benannt (axe: landmark-unique). -->
      <nav aria-label={title} class="space-y-4">
        {#each groups as group, i (group.id ?? `${i}:${group.label ?? ''}`)}
          <div class="space-y-1">
            {#if group.label}
              <p class="px-2 pt-2 text-xs font-medium whitespace-nowrap text-muted-foreground {fade}">{group.label}</p>
            {/if}
            <SideList items={group.items} {activeId} label={group.label ?? title} collapsed={sidebar.collapsed} landmark={false} onreorder={group.onreorder} />
          </div>
        {/each}
      </nav>
    </div>
    {#if footer}
      <div class="mt-auto pt-6 {fade}" inert={sidebar.collapsed}>{@render footer()}</div>
    {/if}
  {/snippet}

  <!-- Am Handy: Titel und die Seiten als Reihe zum Wischen. -->
  {#snippet mobile()}
    <div class="space-y-3 pt-4">
      {#if back}
        <a href={back.href} class="-ml-1 inline-flex items-center gap-0.5 text-sm text-muted-foreground">
          <ChevronLeft size={16} />{back.label}
        </a>
      {/if}
      {#if heading}{@render heading()}{:else}
        <h1 class="truncate text-2xl font-bold tracking-tight">{title}</h1>
      {/if}
      {#if meta}<div class="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">{@render meta()}</div>{/if}
      <nav aria-label={title} class="relative -mx-8 overflow-x-auto px-8 [scrollbar-width:none]">
        <SelectionPill />
        <ul class="flex w-max gap-1.5" bind:this={pillList}>
          {#each flat as row (row.item.id)}
            {@const item = row.item}
            {@const selected = item.id === activeId}
            <li>
              {#if item.locked}
                <span class="relative flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm text-muted-foreground opacity-50">
                  <item.icon size={14} />{item.label}
                </span>
              {:else if renaming === item.id}
                <span class="relative flex items-center gap-1.5 rounded-full border border-ring bg-background px-3 py-[5px] text-sm">
                  <item.icon size={14} />
                  <SideRename
                    {item}
                    class="w-40"
                    ondone={(refocus) => {
                      renaming = null;
                      if (refocus) requestAnimationFrame(() => focusSideItem(pillList, item.id));
                    }}
                  />
                </span>
              {:else}
                <SideItemMenu
                  {item}
                  index={row.index}
                  count={row.count}
                  reorderable={Boolean(row.onreorder)}
                  onrename={() => (renaming = item.id)}
                  onmove={(to) => pillMove(item, row.index, to, row.count, row.onreorder)}
                >
                  {#snippet children(menuProps)}
                    <a
                      {...mergeProps(menuProps, { onkeydown: (e: KeyboardEvent) => pillKey(e, row) })}
                      data-side-item={item.id}
                      href={item.href}
                      target={item.external ? '_blank' : undefined}
                      rel={item.external ? 'noreferrer' : undefined}
                      aria-current={selected ? 'page' : undefined}
                      class="relative flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm whitespace-nowrap transition-colors [-webkit-touch-callout:none]
                        {selected ? 'font-medium text-foreground' : 'text-muted-foreground hover:text-foreground'}"
                    >
                      <item.icon size={14} />{item.label}
                      {#if item.count}<span class="text-xs tabular-nums text-muted-foreground">{item.count}</span>{/if}
                    </a>
                  {/snippet}
                </SideItemMenu>
              {/if}
            </li>
          {/each}
        </ul>
      </nav>
    </div>
  {/snippet}

  <div class="min-w-0 pt-4 pb-8 {breakpoint === 'md' ? 'md:pt-8' : 'lg:pt-8'}">
    {@render children()}
    {#if footer}
      <div class="mt-8 {breakpoint === 'md' ? 'md:hidden' : 'lg:hidden'}">{@render footer()}</div>
    {/if}
  </div>
</EdgeSidebar>
