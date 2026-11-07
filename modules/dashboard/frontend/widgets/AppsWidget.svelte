<!--
  Die Apps des Systems als Raster - eingetragen (Bitwarden …) oder aus einem Modul (die
  Server-Apps von Libre Workspace). Verbindungen wie ERPNext sind keine Apps. Ein Klick öffnet
  die App im neuen Tab; erlaubt sie ein Fenster, öffnet das Fenster-Symbol daneben sie als Fenster.
  Läuft eine nicht, steht ein Punkt dran.
-->
<script lang="ts">
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { icon } from '#core/shell/icons.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { systemApps, windowable } from '#core/shell/systemApps.svelte.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { AppWindow } from '@lucide/svelte';

  let { editing }: WidgetProps = $props();
  let loaded = $state(false);

  onMount(async () => {
    await systemApps.load();
    loaded = true;
  });

  const apps = $derived(systemApps.list);

  const STATES = {
    degraded: { label: 'dashboard.w.apps.degraded', dot: 'bg-warning' },
    stopped: { label: 'dashboard.w.apps.stopped', dot: 'bg-muted-foreground' },
    failed: { label: 'dashboard.w.apps.failed', dot: 'bg-destructive' }
  } as const;

  /** Ein Klick öffnet die Seite im neuen Tab; das Fenster-Symbol daneben ein Fenster. */
  function open(event: MouseEvent) {
    if (editing) event.preventDefault();
  }
</script>

{#if !loaded && apps.length === 0}
  <p class="text-sm text-muted-foreground">{t('dashboard.w.loading')}</p>
{:else}
  <ul class="grid grid-cols-[repeat(auto-fill,minmax(5.5rem,1fr))] gap-1">
    {#each apps as app (app.id)}
      {@const Icon = icon(app.icon)}
      {@const state = app.state && app.state !== 'running' ? STATES[app.state] : undefined}
      <li class="group/app relative">
        <a
          href={safeWebUrl(app.url)}
          target="_blank"
          rel="noopener noreferrer"
          onclick={open}
          title={[app.description || app.label, state ? t(state.label) : ''].filter(Boolean).join(' · ')}
          class="relative flex flex-col items-center gap-1.5 rounded-lg px-1 py-2 text-center hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        >
          {#if app.image}
            <img src={app.image} alt="" class="size-9 rounded-lg object-contain" />
          {:else}
            <span class="flex size-9 items-center justify-center rounded-lg bg-muted text-muted-foreground">
              <Icon class="size-5" />
            </span>
          {/if}
          <span class="line-clamp-2 text-xs font-medium">{app.label}</span>
          {#if state}
            <span class="absolute top-1 right-2 size-2 rounded-full {state.dot}" aria-hidden="true"></span>
            <span class="sr-only">{t(state.label)}</span>
          {/if}
        </a>
        {#if !editing && windowable(app, windowManager.available)}
          <!-- Neben dem Link, nicht darin; mit der Maus beim Darüberfahren, am Finger immer. -->
          <button
            type="button"
            onclick={() => windowManager.openLink({ url: app.url, title: app.label, icon: app.icon })}
            class="absolute top-1 left-1 flex size-6 items-center justify-center rounded-md text-muted-foreground opacity-0 transition-opacity group-hover/app:opacity-100 hover:bg-background hover:text-foreground focus-visible:opacity-100 pointer-coarse:opacity-100"
            aria-label={t('ui.openInWindowNamed', { name: app.label })}
            title={t('ui.openInWindow')}
          >
            <AppWindow class="size-3.5" />
          </button>
        {/if}
      </li>
    {:else}
      <li class="text-sm text-muted-foreground">{t('dashboard.w.apps.none')}</li>
    {/each}
  </ul>
{/if}
