<script lang="ts">
  import { tick } from 'svelte';
  import { goto } from '$app/navigation';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import LinkAppDialog from '#core/platform/looks/LinkAppDialog.svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { icon } from '#core/shell/icons.ts';
  import type { ModuleEntry } from '#core/shell/registry.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { systemApps, windowable, type ShownApp } from '#core/shell/systemApps.svelte.ts';
  import { customTables } from '#core/platform/custom-tables/customTablesState.svelte.ts';
  import { page } from '$app/state';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { AppWindow, Database, Grip, LayoutDashboard, LayoutGrid, Link, Package, Plus, Search } from '@lucide/svelte';
  import { MIN_QUERY, searchAll, type SearchGroup } from '#core/api/search.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';

  /**
   * Der App-Umschalter - wie in Nextcloud: ein Knopf mit dem Raster; er öffnet eine Fläche mit
   * jeder App als rundem Symbol, oben eine Suche. Welche App offen ist, zeigt daneben der Reiter
   * (`CurrentAppTab.svelte`), dahinter die Fenster (Steckplatz `header-start`).
   *
   * Er kennt kein Modul, sondern liest die Registry; ein neues Modul erscheint hier, ohne diese
   * Datei anzufassen. Eine App mit `appStore` (der Store) steht als „+“ am Ende. Von den Apps des
   * Servers (Libre Workspace) stehen nur die ersten vier da - „Alle Apps“ zeigt alles auf dem
   * ganzen Bildschirm, wie die App-Übersicht bei GNOME. Die Einstellungen stehen im Profilmenü.
   */

  /** So viele Apps des Servers stehen im Menü - der Rest unter „Alle Apps“. */
  const SERVER_APPS_SHOWN = 4;

  interface Tile {
    id: string;
    label: string;
    href: string;
    Icon: typeof Grip;
    image?: string;
    active: boolean;
    entry?: ModuleEntry;
    app?: ShownApp;
  }

  let open = $state(false);
  let all = $state(false);
  let query = $state('');
  let searchInput = $state<HTMLInputElement | null>(null);

  const pfad = $derived(page.url.pathname);
  const aktiv = $derived(modules.active(pfad));
  const store = $derived(modules.all.find((m) => m.appStore));
  /** Die Apps des Systems (Nextcloud, Bitwarden …) - nach den Modulen, vor dem Store. */
  const fremde = $derived(systemApps.ensure());
  /** Die eigenen Tabellen (Core 1.3.4) - eine Kachel „Daten“, sobald das Konto eine lesen darf. */
  const daten = $derived(customTables.ensure().some((table) => table.in_menu));

  const eigene = $derived<Tile[]>([
    { id: 'dashboard', label: t('shell.overview'), href: '/dashboard', Icon: LayoutDashboard, active: pfad === '/dashboard' },
    ...modules.all
      .filter((m) => !m.appStore)
      .map((entry) => ({ id: entry.id, label: entry.label, href: entry.href, Icon: icon(entry.icon), image: entry.image, active: aktiv?.id === entry.id, entry })),
    ...(daten ? [{ id: 'daten', label: t('data.title'), href: '/daten', Icon: Database, active: pfad === '/daten' || pfad.startsWith('/daten/') }] : [])
  ]);
  const server = $derived<Tile[]>(
    fremde.map((app) => ({ id: `system:${app.id}`, label: app.label, href: safeWebUrl(app.url) ?? '#', Icon: icon(app.icon), image: app.image, active: false, app }))
  );
  const treffer = $derived.by(() => {
    const q = query.trim().toLowerCase();
    // Nach Name, bei Apps und Links auch nach Adresse - „vault“ findet Bitwarden.
    return q ? [...eigene, ...server].filter((tile) => `${tile.label} ${tile.app?.url ?? ''}`.toLowerCase().includes(q)) : [];
  });

  $effect(() => {
    if (!open && !all) query = '';
  });

  /**
   * Suche über alle Module (Core 1.3.8): ab zwei Zeichen fragt das Menü die Module (`/api/search`),
   * verzögert und mit Abbruch der vorigen Frage. Die Treffer stehen unter den Apps.
   */
  let fundstellen = $state<SearchGroup[]>([]);
  $effect(() => {
    const text = query.trim();
    if (text.length < MIN_QUERY) {
      fundstellen = [];
      return;
    }
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        fundstellen = await searchAll(text, controller.signal);
      } catch {
        // Abgebrochen oder ohne Verbindung - die Apps bleiben.
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  });
  const moduleLabel = (id: string) => modules.all.find((m) => m.id === id.split('.')[0])?.label ?? id;

  /** ⌘K / Strg+K öffnet das Menü mit der Suche - von überall. */
  function kurzbefehl(event: KeyboardEvent) {
    if ((event.metaKey || event.ctrlKey) && !event.altKey && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      open = true;
    }
  }

  /** Beim Öffnen gleich tippen können - die Suche bekommt den Fokus, nicht die erste Kachel. */
  async function focusSearch(event: Event) {
    event.preventDefault();
    await tick();
    searchInput?.focus();
  }

  function schliessen() {
    open = false;
    all = false;
  }

  /** Ein Klick öffnet: Module auf der Seite, Apps und Links im neuen Tab. */
  function oeffnen() {
    schliessen();
  }

  /** Enter in der Suche öffnet den ersten Treffer. */
  function enter(event: KeyboardEvent) {
    if (event.key !== 'Enter') return;
    if (!treffer.length) {
      // Keine App passt: der erste Treffer in den Daten.
      const hit = fundstellen[0]?.hits[0];
      if (!hit) return;
      event.preventDefault();
      schliessen();
      void goto(hit.href);
      return;
    }
    event.preventDefault();
    const first = treffer[0];
    schliessen();
    if (first.app) {
      window.open(first.href, '_blank', 'noopener,noreferrer');
    } else {
      void goto(first.href);
    }
  }

  /** Die App im Fenster statt auf der Seite - nur, wenn ein Modul Fenster zeichnet. */
  function imFenster(tile: Tile) {
    schliessen();
    if (tile.entry) windowManager.openPage({ href: tile.entry.href, title: tile.entry.label, icon: tile.entry.icon });
    else if (tile.app) windowManager.openLink({ url: tile.app.url, title: tile.app.label, icon: tile.app.icon });
  }

  let linkOpen = $state(false);

  function linkHinzufuegen() {
    schliessen();
    linkOpen = true;
  }

  /** Der Store - als Fenster, wenn ein Modul Fenster zeichnet, sonst als Seite. */
  function appInstallieren() {
    schliessen();
    if (!store) return;
    if (windowManager.available) windowManager.openPage({ href: store.href, title: store.label, icon: store.icon });
    else void goto(store.href);
  }

  function alleZeigen() {
    open = false;
    all = true;
  }
</script>

{#snippet kachel(tile: Tile, gross = false)}
  <li class="group/app relative">
    <a
      href={tile.href}
      target={tile.app ? '_blank' : undefined}
      rel={tile.app ? 'noopener noreferrer' : undefined}
      onclick={oeffnen}
      aria-current={tile.active ? 'page' : undefined}
      class="flex flex-col items-center gap-1.5 rounded-lg px-1 py-2.5 text-center transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
    >
      <span
        class="flex items-center justify-center rounded-full transition-colors {gross ? 'size-16' : 'size-12'} {tile.active
          ? 'bg-primary text-primary-foreground shadow-sm'
          : 'bg-muted text-foreground/80'}"
      >
        {#if tile.image}
          <img src={tile.image} alt="" class="{gross ? 'size-9' : 'size-7'} rounded-md object-contain" loading="lazy" />
        {:else}
          <tile.Icon class={gross ? 'size-7' : 'size-6'} />
        {/if}
      </span>
      <span class="line-clamp-2 text-xs leading-tight {tile.active ? 'font-semibold' : 'font-medium'}">{tile.label}</span>
    </a>
    {#if (tile.entry && windowManager.available) || (tile.app && windowable(tile.app, windowManager.available))}
      <!-- Neben dem Link, nicht darin: ein Knopf in einem Link ist kein gültiges
           HTML. Mit der Maus erst beim Darüberfahren, am Finger immer. -->
      <button
        type="button"
        onclick={() => imFenster(tile)}
        class="absolute top-1 right-1 flex size-6 items-center justify-center rounded-md text-muted-foreground opacity-0 transition-opacity group-hover/app:opacity-100 hover:bg-background hover:text-foreground focus-visible:opacity-100 pointer-coarse:opacity-100"
        aria-label={t('ui.openInWindowNamed', { name: tile.label })}
        title={t('ui.openInWindow')}
      >
        <AppWindow class="size-3.5" />
      </button>
    {/if}
  </li>
{/snippet}

{#snippet suche(gross = false)}
  <label class="flex items-center gap-2 rounded-md border border-input bg-background/60 px-2.5 {gross ? 'h-11 text-base' : 'h-9 text-sm'}">
    <Search class="size-4 shrink-0 text-muted-foreground" />
    <input
      bind:this={searchInput}
      bind:value={query}
      onkeydown={enter}
      type="search"
      placeholder={t('shell.apps.search')}
      aria-label={t('shell.apps.search')}
      class="min-w-0 flex-1 bg-transparent outline-none placeholder:text-muted-foreground"
    />
  </label>
{/snippet}

<svelte:window onkeydown={kurzbefehl} />

<Popover.Root bind:open>
  <!-- Ohne `Hint`: der legt selbst einen Knopf um sein Kind, und ein Knopf im
       Knopf ist kein gültiges HTML. -->
  <Popover.Trigger
    class="flex size-9 shrink-0 items-center justify-center rounded-lg transition-colors hover:bg-accent data-[state=open]:bg-accent pointer-coarse:size-11"
    aria-label={t('shell.appsCurrent', { name: aktiv?.label ?? t('shell.overview') })}
    title={t('shell.apps')}
  >
    <Grip class="size-[18px] text-muted-foreground" />
  </Popover.Trigger>

  <Popover.Content align="start" sideOffset={6} class="w-[min(23rem,calc(100vw-1rem))] p-3" onOpenAutoFocus={focusSearch}>
    <nav aria-label={t('shell.apps')} class="space-y-3">
      {@render suche()}
      {#if query.trim()}
        {#if treffer.length}
          <ul class="grid grid-cols-4 gap-1">
            {#each treffer as tile (tile.id)}{@render kachel(tile)}{/each}
          </ul>
        {:else if !fundstellen.length}
          <p class="px-1 py-4 text-center text-sm text-muted-foreground">{t('shell.apps.none')}</p>
        {/if}
        {#each fundstellen as group (group.module)}
          <section aria-label={moduleLabel(group.module)} class="space-y-0.5">
            <h3 class="px-1 text-xs font-medium text-muted-foreground">{moduleLabel(group.module)}</h3>
            <ul>
              {#each group.hits as hit (hit.href + hit.title)}
                <li>
                  <a
                    href={hit.href}
                    onclick={oeffnen}
                    class="block rounded-md px-2 py-1.5 transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                  >
                    <span class="block truncate text-sm">{hit.title}</span>
                    <span class="block truncate text-xs text-muted-foreground">
                      {hit.kind ? t(hit.kind) : ''}{#if hit.number}{hit.kind ? ' · ' : ''}<RecordNumber value={hit.number} copy={false} />{/if}{(hit.kind || hit.number) && hit.detail ? ' · ' : ''}{hit.detail}
                    </span>
                  </a>
                </li>
              {/each}
            </ul>
          </section>
        {/each}
      {:else}
        <ul class="grid grid-cols-4 gap-1">
          {#each eigene as tile (tile.id)}{@render kachel(tile)}{/each}
          {#each server.slice(0, SERVER_APPS_SHOWN) as tile (tile.id)}{@render kachel(tile)}{/each}
          {#if server.length > SERVER_APPS_SHOWN}
            <li>
              <button
                type="button"
                onclick={alleZeigen}
                class="flex w-full flex-col items-center gap-1.5 rounded-lg px-1 py-2.5 text-center transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              >
                <span class="flex size-12 items-center justify-center rounded-full bg-muted text-foreground/80">
                  <LayoutGrid class="size-6" />
                </span>
                <span class="text-xs leading-tight font-medium">{t('shell.apps.more', { count: server.length - SERVER_APPS_SHOWN })}</span>
              </button>
            </li>
          {/if}
          <li>
            <!-- Wie „Hinzufügen“ im Dashboard: Link (in der Datenbank) oder App aus dem Store. -->
            <DropdownMenu.Root>
              <DropdownMenu.Trigger
                class="flex w-full flex-col items-center gap-1.5 rounded-lg px-1 py-2.5 text-center transition-colors hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              >
                <span
                  class="flex size-12 items-center justify-center rounded-full border-2 border-dashed border-muted-foreground/40 text-muted-foreground"
                >
                  <Plus class="size-6" />
                </span>
                <span class="text-xs leading-tight font-medium text-muted-foreground">{t('shell.apps.add')}</span>
              </DropdownMenu.Trigger>
              <DropdownMenu.Content align="end">
                <DropdownMenu.Item onclick={linkHinzufuegen}>
                  <Link class="size-4" />{t('shell.apps.addLink')}
                </DropdownMenu.Item>
                {#if store}
                  <DropdownMenu.Item onclick={appInstallieren}>
                    <Package class="size-4" />{t('shell.apps.installApp')}
                  </DropdownMenu.Item>
                {/if}
              </DropdownMenu.Content>
            </DropdownMenu.Root>
          </li>
        </ul>
      {/if}
    </nav>
  </Popover.Content>
</Popover.Root>

<!-- Alle Apps auf dem ganzen Bildschirm - wie die App-Übersicht bei GNOME. -->
<Dialog.Root bind:open={all}>
  <Dialog.Content
    class="top-0 left-0 h-dvh w-full max-w-none translate-x-0 translate-y-0 content-start overflow-y-auto rounded-none border-0 bg-background/85 p-4 backdrop-blur-xl sm:max-w-none sm:p-10"
    onOpenAutoFocus={focusSearch}
  >
    <Dialog.Title class="sr-only">{t('shell.apps.all')}</Dialog.Title>
    <div class="mx-auto w-full max-w-4xl space-y-8 pt-6">
      <div class="mx-auto max-w-md">{@render suche(true)}</div>
      {#if query.trim()}
        {#if treffer.length}
          <ul class="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-6">
            {#each treffer as tile (tile.id)}{@render kachel(tile, true)}{/each}
          </ul>
        {:else}
          <p class="text-center text-sm text-muted-foreground">{t('shell.apps.none')}</p>
        {/if}
      {:else}
        <section class="space-y-3">
          <h2 class="text-lg font-semibold tracking-tight">{t('shell.apps.own')}</h2>
          <ul class="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-6">
            {#each eigene as tile (tile.id)}{@render kachel(tile, true)}{/each}
          </ul>
        </section>
        {#if server.length}
          <section class="space-y-3">
            <h2 class="text-lg font-semibold tracking-tight">{t('shell.apps.server')}</h2>
            <ul class="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:grid-cols-6">
              {#each server as tile (tile.id)}{@render kachel(tile, true)}{/each}
            </ul>
          </section>
        {/if}
      {/if}
    </div>
  </Dialog.Content>
</Dialog.Root>

<LinkAppDialog bind:open={linkOpen} onsaved={(apps) => systemApps.set(apps)} />
