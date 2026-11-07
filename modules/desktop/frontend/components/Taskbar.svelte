<script lang="ts">
  import { AppWindow, ChevronDown, Keyboard, X } from '@lucide/svelte';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import type { ManagedWindow } from '#core/shell/windows.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { desktopState } from '../lib/desktopState.svelte';

  /**
   * Die Taskleiste - Steckplatz `header-start`: links in der Kopfzeile, gleich neben dem Reiter
   * der App (`core/frontend/shell/CurrentAppTab.svelte`), also alles Offene an einer Stelle.
   *
   * Übernommen aus `Taskbar.svelte` im WebSuite-Frontend: jedes offene Fenster
   * ein Knopf, ein Klick wie unter Windows (öffnen, nach vorn, minimieren); ein
   * minimiertes ist blasser. Angeheftete Apps gibt es nicht - die stehen im App-Menü.
   * Ohne offene Fenster zeigt sie nichts.
   *
   * Ab `md` stehen die Knöpfe nebeneinander (ab `lg` mit Titel), dahinter die **Fensterliste**
   * (Desktop 0.4) mit Zähler: jedes Fenster mit Schließen, „Alle schließen“ und die Tastenkürzel.
   * Darunter ist in der Kopfzeile kein Platz für Knöpfe: dort nur die Liste.
   * Bis die Fenster des Kontos geladen sind (`desktopState.ready`), zeigt sie nichts.
   *
   * Das Fenster vorn steht hell (Schrift und Symbol), die übrigen grau - ohne Hinterlegung.
   * Die eingeklappte Liste („Fenster“) gibt es am Rechner erst ab `LISTE_AB` Fenstern; darunter
   * stehen alle in der Leiste. Am Handy (unter `md`) ist sie der einzige Weg zu den Fenstern. Beim Drüberfahren ein X zum Schließen.
   */

  let listeOffen = $state(false);
  /** Ab so vielen offenen Fenstern erscheint die eingeklappte Liste auch am Rechner. */
  const LISTE_AB = 5;
  const listeAmRechner = $derived(windowManager.all.length >= LISTE_AB);

  function zustand(win: ManagedWindow): string {
    if (win.state === 'minimized') return t('desktop.taskbar.minimized');
    return vorn(win) ? t('desktop.taskbar.front') : t('desktop.taskbar.open');
  }

  function vorn(win: ManagedWindow): boolean {
    return win.state !== 'minimized' && windowManager.topmost?.id === win.id;
  }

  function klick(win: ManagedWindow) {
    windowManager.toggle({ id: win.id, kind: win.kind, title: win.title });
  }

  /** Gewählt aus der Liste: der Fokus geht ins Fenster, nicht zurück an den Knopf der Liste. */
  let gewaehlt = false;

  function waehlen(win: ManagedWindow) {
    gewaehlt = true;
    listeOffen = false;
    windowManager.present(win.id);
  }

  function alleSchliessen() {
    listeOffen = false;
    windowManager.closeAll();
  }

  function kuerzel() {
    gewaehlt = true;
    listeOffen = false;
    desktopState.overviewOpen = true;
  }
</script>

{#snippet symbol(win: ManagedWindow, klasse: string)}
  {#if win.icon}
    {@const Icon = icon(win.icon)}
    <Icon class={klasse} />
  {:else}
    <AppWindow class={klasse} />
  {/if}
{/snippet}

{#if desktopState.ready && windowManager.all.length > 0}
  <nav aria-label={t('desktop.taskbar.label')} class="relative me-1 hidden min-w-0 items-center gap-0.5 md:flex">
    {#each windowManager.all as win (win.id)}
      <div class="group relative flex items-center rounded-full" data-front={vorn(win) ? '' : undefined}>
        <button
          type="button"
          onclick={() => klick(win)}
          aria-pressed={win.state !== 'minimized'}
          title="{t(win.title)} – {zustand(win)}"
          class="relative flex h-9 items-center gap-1.5 rounded-full px-3 text-sm font-medium {vorn(win)
            ? 'text-foreground'
            : 'text-muted-foreground transition-colors group-hover:text-foreground'}"
        >
          {@render symbol(win, `size-4 shrink-0 ${win.state === 'minimized' ? 'opacity-60' : ''}`)}
          <!-- Minimiert: das Symbol blasser, die Schrift bleibt grau (blasser wäre zu wenig Kontrast). -->
          <span class="hidden max-w-32 truncate lg:inline">
            {t(win.title)}
          </span>
        </button>
        <!-- Das X zieht beim Drüberfahren auf, statt zu springen. -->
        <div class="grid grid-cols-[0fr] opacity-0 transition-[grid-template-columns,opacity] duration-200 ease-in-out motion-reduce:transition-none group-focus-within:grid-cols-[1fr] group-focus-within:opacity-100 group-hover:grid-cols-[1fr] group-hover:opacity-100 pointer-coarse:grid-cols-[1fr] pointer-coarse:opacity-100">
          <div class="min-w-0 overflow-hidden">
            <button
              type="button"
              onclick={() => windowManager.close(win.id)}
              title={t('desktop.taskbar.close', { name: t(win.title) })}
              aria-label={t('desktop.taskbar.close', { name: t(win.title) })}
              class="text-muted-foreground hover:bg-foreground/10 hover:text-foreground me-1 flex size-6 shrink-0 items-center justify-center rounded"
            >
              <X class="size-3.5" />
            </button>
          </div>
        </div>
      </div>
    {/each}
  </nav>

  <Popover.Root bind:open={listeOffen}>
    <Popover.Trigger
      class="hover:bg-accent data-[state=open]:bg-accent text-muted-foreground hover:text-foreground relative flex size-9 items-center justify-center gap-0.5 rounded-md pointer-coarse:size-11 md:w-auto md:rounded-full md:px-2.5 md:text-sm md:font-medium {listeAmRechner ? '' : 'md:hidden'}"
      aria-label={t('desktop.list.button', { count: windowManager.all.length })}
      title={t('desktop.list.label')}
    >
      <AppWindow class="size-5 md:hidden" />
      <!-- Eine Zahl für beide Breiten: am Handy als Abzeichen am Symbol, am Rechner daneben. Der Name
           des Knopfs („Fenster: 3“) enthält sie so, wie man sie sieht (WCAG 2.5.3). -->
      <span
        class="bg-primary text-primary-foreground absolute top-0.5 right-0.5 flex size-4 items-center justify-center rounded-full text-[10px] font-medium tabular-nums md:static md:size-auto md:bg-transparent md:text-sm md:text-inherit"
      >
        {windowManager.all.length}
      </span>
      <ChevronDown class="hidden size-3.5 md:block" />
    </Popover.Trigger>
    <Popover.Content
      align="start"
      sideOffset={8}
      class="w-72 p-1"
      aria-label={t('desktop.list.label')}
      onCloseAutoFocus={(event) => {
        if (gewaehlt) event.preventDefault();
        gewaehlt = false;
      }}
    >
      <ul>
        {#each windowManager.all as win (win.id)}
          <li>
            <div class="flex items-center gap-1">
              <button
                type="button"
                onclick={() => waehlen(win)}
                class="hover:bg-accent flex min-w-0 flex-1 items-center gap-2 rounded-md px-2 py-2 text-left text-sm"
              >
                {@render symbol(win, 'size-4 shrink-0 text-muted-foreground')}
                <span class="min-w-0 flex-1 truncate">{t(win.title)}</span>
                <span class="text-muted-foreground text-xs">{zustand(win)}</span>
              </button>
              <button
                type="button"
                onclick={() => windowManager.close(win.id)}
                aria-label={t('desktop.taskbar.close', { name: t(win.title) })}
                title={t('desktop.taskbar.close', { name: t(win.title) })}
                class="text-muted-foreground hover:bg-accent hover:text-foreground flex size-9 shrink-0 items-center justify-center rounded-md"
              >
                <X class="size-4" />
              </button>
            </div>
          </li>
        {/each}
      </ul>
      <div class="mt-1 flex items-center justify-between gap-2 border-t px-1 pt-1">
        <button
          type="button"
          onclick={kuerzel}
          class="hover:bg-accent text-muted-foreground hover:text-foreground flex items-center gap-2 rounded-md px-2 py-2 text-sm"
        >
          <Keyboard class="size-4" />
          {t('desktop.list.shortcuts')}
        </button>
        <button
          type="button"
          onclick={alleSchliessen}
          class="hover:bg-accent text-muted-foreground hover:text-foreground rounded-md px-2 py-2 text-sm"
        >
          {t('desktop.list.closeAll')}
        </button>
      </div>
    </Popover.Content>
  </Popover.Root>
{/if}
