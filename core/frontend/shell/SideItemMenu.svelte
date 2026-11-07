<script lang="ts">
  import type { Snippet } from 'svelte';
  import { ArrowDown, ArrowUp, Ellipsis, Pencil } from '@lucide/svelte';
  import * as ContextMenu from '#core/design/ui/context-menu/index.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import { buttonVariants } from '#core/design/ui/button/index.ts';
  import { cn } from '#core/design/utils.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { hasMenu, type SideItem, type SideMenuEntry } from './sideList.ts';

  /**
   * Das Menü einer Zeile der Seitenleiste (Core 1.3.8): dieselben Einträge als Kontextmenü am Link
   * (Rechtsklick, langes Tippen am Handy) und, mit `button`, hinter einem ⋯-Knopf neben dem Link.
   * Ohne Einträge (`hasMenu`) zeichnet es nur den Link.
   *
   * „Umbenennen“ steht oben, wenn die Zeile `onrename` hat; „Nach oben/unten“, wenn die Gruppe
   * sortierbar ist; dann die eigenen Einträge, Rotes zuletzt hinter einer Trennlinie.
   */
  interface Props {
    item: SideItem;
    index: number;
    count: number;
    reorderable: boolean;
    /** „Umbenennen“ gewählt - die Zeile zeigt ihr Eingabefeld. */
    onrename: () => void;
    onmove: (to: number) => void;
    /** Der ⋯-Knopf (in der Leiste ja, in der Handy-Reihe nein - dort langes Tippen). */
    button?: boolean;
    buttonClass?: string;
    /** Der Link; bekommt die Eigenschaften des Kontextmenüs zum Verteilen. */
    children: Snippet<[Record<string, unknown>]>;
  }

  let { item, index, count, reorderable, onrename, onmove, button = false, buttonClass = '', children }: Props = $props();

  let active = $derived(hasMenu(item, reorderable));
  /** Wann das Kontextmenü aufging - der Klick nach dem langen Tippen öffnet dann nicht den Link. */
  let openedAt = 0;
  /** Nach „Umbenennen“ den Fokus nicht zurück an den Auslöser geben - er gehört dem Eingabefeld. */
  let keepFocus = false;

  let entries = $derived.by(() => {
    const own = item.menu ?? [];
    const list: (SideMenuEntry & { separator?: boolean })[] = [];
    if (item.onrename) list.push({ label: t('shell.sideList.rename'), icon: Pencil, onselect: () => { keepFocus = true; onrename(); } });
    if (reorderable) {
      list.push({ label: t('shell.sideList.up'), icon: ArrowUp, disabled: index === 0, onselect: () => onmove(index - 1) });
      list.push({ label: t('shell.sideList.down'), icon: ArrowDown, disabled: index >= count - 1, onselect: () => onmove(index + 1) });
    }
    const plain = own.filter((e) => !e.destructive);
    const red = own.filter((e) => e.destructive);
    list.push(...plain.map((e, n) => ({ ...e, separator: n === 0 && list.length > 0 })));
    list.push(...red.map((e, n) => ({ ...e, separator: n === 0 && list.length > 0 })));
    return list;
  });

  function guard(event: MouseEvent) {
    if (Date.now() - openedAt < 800) {
      event.preventDefault();
      event.stopPropagation();
    }
  }

  function closeFocus(event: Event) {
    if (keepFocus) {
      event.preventDefault();
      keepFocus = false;
    }
  }
</script>

{#snippet list(M: typeof DropdownMenu | typeof ContextMenu)}
  {#each entries as entry (entry.label)}
    {#if entry.separator}<M.Separator />{/if}
    <M.Item variant={entry.destructive ? 'destructive' : 'default'} disabled={entry.disabled} onSelect={entry.onselect}>
      {#if entry.icon}<entry.icon />{/if}{entry.label}
    </M.Item>
  {/each}
{/snippet}

{#if !active}
  {@render children({})}
{:else}
  <ContextMenu.Root onOpenChange={(open) => { if (open) openedAt = Date.now(); }}>
    <ContextMenu.Trigger>
      {#snippet child({ props })}
        {@render children({ ...props, onclickcapture: guard })}
      {/snippet}
    </ContextMenu.Trigger>
    <ContextMenu.Content class="w-52" onCloseAutoFocus={closeFocus}>
      {@render list(ContextMenu)}
    </ContextMenu.Content>
  </ContextMenu.Root>
  {#if button}
    <DropdownMenu.Root>
      <DropdownMenu.Trigger
        class={cn(buttonVariants({ variant: 'ghost', size: 'icon-sm' }), 'size-7 text-muted-foreground', buttonClass)}
        aria-label={t('shell.sideList.menu', { name: item.label })}
      >
        <Ellipsis />
      </DropdownMenu.Trigger>
      <DropdownMenu.Content align="start" class="w-52" onCloseAutoFocus={closeFocus}>
        {@render list(DropdownMenu)}
      </DropdownMenu.Content>
    </DropdownMenu.Root>
  {/if}
{/if}
