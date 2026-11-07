<!--
  Lesezeichen: Gruppen mit Überschrift und Links in Spalten (eine bis drei, je nach Breite des
  Widgets). Links gehen durch `safeWebUrl` und öffnen in einem neuen Tab. Bearbeitet wird im
  Dialog (Stift oben rechts), gespeichert in den Einstellungen des Widgets (`setConfig`).
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { Pencil, Plus } from '@lucide/svelte';
  import BookmarksDialog from './BookmarksDialog.svelte';
  import { linkLabel, normalizeGroups, type BookmarksConfig } from './bookmarks';

  let { config, setConfig, editing }: WidgetProps<Partial<BookmarksConfig>> = $props();
  const groups = $derived(normalizeGroups(config.groups));
  let open = $state(false);
</script>

<div class="group/bookmarks relative h-full">
  {#if groups.length === 0}
    <button
      type="button"
      class="flex h-full w-full items-center justify-center gap-2 rounded-md border border-dashed bg-card text-sm text-muted-foreground hover:text-foreground"
      onclick={() => (open = true)}
    >
      <Plus class="size-4" />{t('dashboard.links.empty')}
    </button>
  {:else}
    <ScrollArea class="h-full @container">
      <div class="grid grid-cols-1 gap-x-6 gap-y-4 pr-2 @sm:grid-cols-2 @2xl:grid-cols-3 {editing ? 'pointer-events-none' : ''}">
        {#each groups as group, g (g)}
          <section class="min-w-0 space-y-1.5">
            {#if group.title}
              <h3 class="text-xs font-medium tracking-wide text-muted-foreground uppercase">{group.title}</h3>
            {/if}
            <ul class="space-y-1">
              {#each group.links as link, l (l)}
                {@const href = safeWebUrl(link.url)}
                {#if href}
                  <li class="min-w-0">
                    <a {href} target="_blank" rel="noopener noreferrer" class="block truncate text-sm hover:text-primary hover:underline">
                      {linkLabel(link)}
                    </a>
                  </li>
                {/if}
              {/each}
            </ul>
          </section>
        {/each}
      </div>
    </ScrollArea>
    <div class="absolute top-0 right-0 opacity-0 transition-opacity group-hover/bookmarks:opacity-100 focus-within:opacity-100 {editing ? 'opacity-100' : ''}">
      <Hint text={t('dashboard.links.edit')}>
        <Button variant="ghost" size="icon-xs" aria-label={t('dashboard.links.edit')} onclick={() => (open = true)}>
          <Pencil />
        </Button>
      </Hint>
    </div>
  {/if}
</div>

<BookmarksDialog bind:open {groups} onsave={(next) => setConfig({ groups: next })} />
