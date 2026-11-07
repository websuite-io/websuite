<script lang="ts">
  import { mergeProps } from 'bits-ui';
  import * as Tooltip from '#core/design/ui/tooltip/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { dropIndex, hasMenu, keyIndex, type SideItem } from './sideList';
  import { focusSideItem, moveSideItem, sideAnnouncement } from './sideActions.svelte.ts';
  import SideItemMenu from './SideItemMenu.svelte';
  import SideRename from './SideRename.svelte';
  import { ChevronRight, ExternalLink, Lock } from '@lucide/svelte';

  /**
   * Eine Navigationsliste wie in den Apple-Einstellungen.
   *
   * Zwei Gestalten derselben Einträge:
   *
   * - `sidebar` - die Spalte am Schreibtisch: kompakte Zeilen wie in Nextcloud - das
   *   Symbol frei, ohne Kachel; der gewählte Eintrag leicht hinterlegt (wie die Reiter
   *   oben in der Kopfzeile) mit einem kurzen Strich links.
   * - `list` - das Handy: eine Karte über die volle Breite mit Trennlinien und
   *   `›` rechts, wie die Einstellungen auf dem iPhone. Dort gibt es keine
   *   Auswahl; man tippt und landet auf der Seite.
   *
   * Die Symbole sind bewusst einfarbig: bunte Kacheln je Eintrag lenkten mehr
   * ab, als sie halfen.
   *
   * Jede Zeile ist ein Link, kein Knopf: so funktionieren Zurück im Browser,
   * „in neuem Tab öffnen" und die Adresse als Lesezeichen.
   *
   * Optional (Core 1.3.8, nur `sidebar`): je Zeile ein ⋯-Menü (`item.menu`, `item.onrename`), das bei
   * Hover und Fokus erscheint, am Touchgerät immer; Rechtsklick öffnet dasselbe Menü. Umbenennen
   * geschieht in der Zeile (auch F2). Mit `onreorder` lässt sich die Liste durch Ziehen sortieren,
   * mit der Tastatur über Alt + Pfeil hoch/runter oder „Nach oben/unten“ im Menü.
   */
  interface Props {
    items: SideItem[];
    activeId?: string | null;
    variant?: 'sidebar' | 'list';
    /** Für Vorleseanwendungen - z. B. „Einstellungen" oder „Modi". */
    label: string;
    /** Nur die Symbole, der Name im Tooltip - die eingeklappte Seitenleiste. */
    collapsed?: boolean;
    /**
     * `false`: eine Gruppe in einer umgebenden Navigation (`AppSidebarLayout` mit mehreren
     * Gruppen) - sonst stünden mehrere gleich benannte `nav` auf der Seite (axe: landmark-unique).
     */
    landmark?: boolean;
    /** Sortieren erlauben (siehe `SideGroup.onreorder`). */
    onreorder?: (from: number, to: number) => void;
  }

  let { items, activeId = null, variant = 'sidebar', label, collapsed = false, landmark = true, onreorder }: Props = $props();

  let listEl = $state<HTMLUListElement | null>(null);
  let renaming = $state<string | null>(null);
  let dragFrom = $state<number | null>(null);
  let dropAt = $state<{ index: number; after: boolean } | null>(null);
  let canDrag = $derived(Boolean(onreorder) && !collapsed && !renaming);

  function move(item: SideItem, from: number, to: number) {
    if (onreorder) void moveSideItem(item, from, to, items.length, onreorder, listEl);
  }

  function onkeydown(event: KeyboardEvent, item: SideItem, index: number) {
    if (event.key === 'F2' && item.onrename) {
      event.preventDefault();
      renaming = item.id;
    } else if (event.altKey && onreorder) {
      const to = keyIndex(event.key, index, items.length);
      if (to !== null) {
        event.preventDefault();
        move(item, index, to);
      }
    }
  }

  function dragstart(event: DragEvent, item: SideItem, index: number) {
    if (!canDrag) return;
    dragFrom = index;
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = 'move';
      event.dataTransfer.setData('text/plain', item.label);
    }
  }

  function dragover(event: DragEvent, index: number) {
    if (dragFrom === null) return;
    event.preventDefault();
    const box = (event.currentTarget as HTMLElement).getBoundingClientRect();
    dropAt = { index, after: event.clientY > box.top + box.height / 2 };
  }

  function drop(event: DragEvent) {
    if (dragFrom === null || !dropAt) return dragend();
    event.preventDefault();
    const to = dropIndex(dragFrom, dropAt.index, dropAt.after);
    const from = dragFrom;
    dragend();
    if (to !== null) move(items[from], from, to);
  }

  function dragend() {
    dragFrom = null;
    dropAt = null;
  }

  function renamed(item: SideItem, refocus: boolean) {
    renaming = null;
    if (refocus) requestAnimationFrame(() => focusSideItem(listEl, item.id));
  }

</script>

{#snippet tile(item: SideItem, selected: boolean)}
  <span
    class="flex size-6 shrink-0 items-center justify-center rounded-[7px] border
      {selected ? 'border-primary/20 bg-background text-primary' : 'bg-muted text-muted-foreground'}"
  >
    <item.icon size={14} strokeWidth={2.25} />
  </span>
{/snippet}

{#snippet symbol(item: SideItem, selected: boolean)}
  <item.icon size={16} class="shrink-0 {selected ? 'text-foreground' : 'text-muted-foreground'}" />
{/snippet}

<svelte:element this={landmark ? 'nav' : 'div'} role={landmark ? undefined : 'group'} aria-label={label}>
  {#if variant === 'sidebar'}
    <!--
      Eingeklappt und ausgeklappt sind **dieselben** Zeilen: das Symbol bleibt, wo es ist,
      die Zeile wird schmal und der Text blendet aus. Ein zweites Layout für eingeklappt
      liess die Symbole beim Umschalten springen. Eingeklappt steht der Name im Tooltip.
    -->
    <Tooltip.Provider delayDuration={300}>
      <ul class="space-y-0.5" bind:this={listEl}>
        {#each items as item, index (item.id)}
          {@const selected = item.id === activeId}
          {@const fade = `transition-opacity duration-200 motion-reduce:transition-none ${collapsed ? 'opacity-0' : ''}`}
          {@const menu = !collapsed && hasMenu(item, Boolean(onreorder))}
          <li
            class="group/row relative {dragFrom === index ? 'opacity-50' : ''}"
            draggable={canDrag && !item.locked ? 'true' : undefined}
            ondragstart={(e) => dragstart(e, item, index)}
            ondragover={(e) => dragover(e, index)}
            ondrop={drop}
            ondragend={dragend}
          >
            {#if dropAt?.index === index && dragFrom !== null}
              <span class="pointer-events-none absolute right-2 left-2 h-0.5 rounded-full bg-primary {dropAt.after ? '-bottom-px' : '-top-px'}" aria-hidden="true"></span>
            {/if}
            {#if renaming === item.id}
              <div class="flex w-full items-center gap-3 rounded-md border border-ring bg-background px-3 py-[7px]">
                {@render symbol(item, true)}
                <SideRename {item} ondone={(refocus) => renamed(item, refocus)} />
              </div>
            {:else}
            <SideItemMenu
              {item}
              {index}
              count={items.length}
              reorderable={Boolean(onreorder) && !collapsed}
              onrename={() => (renaming = item.id)}
              onmove={(to) => move(item, index, to)}
              button={menu}
              buttonClass="absolute top-1/2 right-1 -translate-y-1/2 opacity-0 group-hover/row:opacity-100 focus-visible:opacity-100 data-[state=open]:opacity-100 [@media(hover:none)]:opacity-100"
            >
              {#snippet children(menuProps)}
            <Tooltip.Root disabled={!collapsed && !item.locked}>
              <Tooltip.Trigger>
                {#snippet child({ props })}
                  {#if item.locked}
                    <span
                      {...props}
                      class="relative flex cursor-not-allowed items-center gap-3 overflow-hidden rounded-md px-3 py-2 text-sm text-muted-foreground opacity-60
                        transition-[width] duration-200 motion-reduce:transition-none {collapsed ? 'w-10' : 'w-full'}"
                    >
                      {@render symbol(item, false)}
                      <span class="flex-1 truncate text-left whitespace-nowrap {fade}">{item.label}</span>
                      <Lock size={13} class={fade} />
                    </span>
                  {:else}
                    <a
                      {...mergeProps(menuProps, props, { onkeydown: (e: KeyboardEvent) => onkeydown(e, item, index) })}
                      data-side-item={item.id}
                      href={item.href}
                      target={item.external ? '_blank' : undefined}
                      rel={item.external ? 'noreferrer' : undefined}
                      aria-current={selected ? 'page' : undefined}
                      aria-label={collapsed ? item.label : undefined}
                      aria-keyshortcuts={onreorder && !collapsed ? 'Alt+ArrowUp Alt+ArrowDown' : undefined}
                      class="relative flex items-center gap-3 overflow-hidden rounded-md px-3 py-2 text-sm
                        transition-[width,background-color,color] duration-200 motion-reduce:transition-none {collapsed ? 'w-10' : 'w-full'}
                        {menu ? 'pr-9' : ''}
                        {selected ? 'bg-foreground/[0.07] font-medium text-foreground' : 'text-muted-foreground hover:bg-foreground/[0.04] hover:text-foreground'}"
                    >
                      <span
                        class="absolute top-1/2 left-0 h-4 w-0.5 -translate-y-1/2 rounded-full bg-primary transition-opacity duration-200 motion-reduce:transition-none {selected
                          ? 'opacity-100'
                          : 'opacity-0'}"
                        aria-hidden="true"
                      ></span>
                      {@render symbol(item, selected)}
                      <span class="flex-1 truncate whitespace-nowrap {fade}">{item.label}</span>
                      {#if item.count}
                        <span class="text-xs tabular-nums text-muted-foreground {fade}">{item.count}</span>
                      {/if}
                      {#if item.external}
                        <ExternalLink size={13} class="text-muted-foreground {fade}" />
                      {/if}
                      {#if item.dot}
                        <span class="size-2 shrink-0 rounded-full bg-primary {fade}" role="img" aria-label={t('shell.sideList.changed')}></span>
                      {/if}
                      {#if item.dot || item.count}
                        <!-- Eingeklappt: ein Punkt am Symbol statt Zahl oder Punkt am Ende. -->
                        <span
                          class="absolute top-1 left-6 size-1.5 rounded-full transition-opacity duration-200 motion-reduce:transition-none
                            {item.dot ? 'bg-primary' : 'bg-muted-foreground'} {collapsed ? 'opacity-100' : 'opacity-0'}"
                          aria-hidden="true"
                        ></span>
                      {/if}
                    </a>
                  {/if}
                {/snippet}
              </Tooltip.Trigger>
              <Tooltip.Content side="right" class="max-w-64">
                {item.locked ? (item.lockedHint ?? t('shell.sideList.locked')) : item.label}
              </Tooltip.Content>
            </Tooltip.Root>
              {/snippet}
            </SideItemMenu>
            {/if}
          </li>
        {/each}
      </ul>
    </Tooltip.Provider>
    {#if landmark && onreorder}<p class="sr-only" aria-live="polite">{sideAnnouncement.text}</p>{/if}
  {:else}
    <ul class="divide-y overflow-hidden rounded-xl border bg-card">
      {#each items as item (item.id)}
        <li>
          {#if item.locked}
            <div class="flex items-center gap-3 px-4 py-3 text-muted-foreground opacity-60">
              {@render tile(item, false)}
              <span class="flex-1">
                <span class="block">{item.label}</span>
                {#if item.lockedHint}<span class="block text-xs">{item.lockedHint}</span>{/if}
              </span>
              <Lock size={15} />
            </div>
          {:else}
            <a href={item.href} class="flex min-h-12 items-center gap-3 px-4 py-3 transition-colors active:bg-accent">
              {@render tile(item, false)}
              <span class="flex-1">{item.label}</span>
              {#if item.dot}<span class="size-2 rounded-full bg-primary" role="img" aria-label={t('shell.sideList.changed')}></span>{/if}
              <ChevronRight size={18} class="text-muted-foreground" />
            </a>
          {/if}
        </li>
      {/each}
    </ul>
  {/if}
</svelte:element>
