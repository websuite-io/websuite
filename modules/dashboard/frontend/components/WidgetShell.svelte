<!--
  Der Rahmen um jedes Widget - einer für alle, damit kein Widget sein eigenes
  Design mitbringt.

  Er übernimmt, was jedes Widget bräuchte: Kopfzeile mit Symbol und Titel, den
  Zustand, den das Widget meldet (`report`), die Markierung „Beispieldaten“,
  Laden (die Komponente wird erst hier geholt), Fehler (eine eigene Grenze je
  Widget - ein kaputtes Widget nimmt die Seite nicht mit) und im
  Bearbeitungsmodus Griff, Grössen, Einstellungen und Entfernen.

  Das Widget selbst zeichnet nur seinen Inhalt.
-->
<script lang="ts">
  import { untrack } from 'svelte';
  import * as Card from '#core/design/ui/card/index.ts';
  import * as DropdownMenu from '#core/design/ui/dropdown-menu/index.ts';
  import * as Dialog from '#core/design/ui/dialog/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { icon } from '#core/shell/icons.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { WIDGET_SIZES, widgetConfig, widgetHref, type RegisteredWidget, type WidgetSizeName, type WidgetStatus } from '#core/shell/widgets.ts';
  import { ArrowRight, Ellipsis, GripVertical, Maximize2, PackageX, RotateCcw, Settings2, Trash2, TriangleAlert } from '@lucide/svelte';
  import { sizeName, type Placement } from '../lib/layout';

  interface Props {
    placement: Placement;
    /** `undefined`: das Modul dieses Widgets ist nicht da oder abgeschaltet. */
    widget: RegisteredWidget | undefined;
    editing: boolean;
    dragging?: boolean;
    onremove: () => void;
    onsize: (size: WidgetSizeName) => void;
    onconfigure: () => void;
    onconfig: (config: Record<string, unknown>) => void;
    /** Der Griff: Zeiger zum Ziehen, Pfeiltasten zum Schieben. */
    onhandlepointerdown?: (event: PointerEvent) => void;
    onhandlekeydown?: (event: KeyboardEvent) => void;
    onresizepointerdown?: (event: PointerEvent) => void;
  }

  let {
    placement,
    widget,
    editing,
    dragging = false,
    onremove,
    onsize,
    onconfigure,
    onconfig,
    onhandlepointerdown,
    onhandlekeydown,
    onresizepointerdown
  }: Props = $props();

  let status = $state<WidgetStatus | null>(null);
  const Icon = $derived(icon(widget?.icon));
  const config = $derived(widgetConfig(widget, placement.config));
  const title = $derived(
    (typeof placement.config?.title === 'string' && placement.config.title) ||
      widget?.label?.(config) ||
      (widget?.title && t(widget.title)) ||
      placement.type
  );
  const current = $derived(sizeName(placement));
  /** „Alle anzeigen →“ - der Text erst ab halber Breite, schmaler nur der Pfeil. */
  const all = $derived(widgetHref(widget, config));
  /** Ohne Kopfzeile - das Widget füllt die Karte selbst (eine App, ein Link). */
  const bare = $derived(widget?.frame === 'bare');
  /**
   * Leistung (Dashboard 0.4): ein Widget lädt erst, wenn es in die Nähe des sichtbaren Bereichs kommt -
   * eine Seite mit 30 Widgets holt nicht 30 Komponenten und deren Daten auf einmal. Ohne
   * `IntersectionObserver` (Tests, alte Browser) gleich.
   */
  let root = $state<HTMLElement | null>(null);
  let seen = $state(typeof IntersectionObserver === 'undefined');
  $effect(() => {
    if (seen || !root) return;
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          seen = true;
          observer.disconnect();
        }
      },
      { rootMargin: '200px' }
    );
    observer.observe(root);
    return () => observer.disconnect();
  });
  // Einmal je Widget-Typ laden, nicht bei jedem Zeichnen - und erst, wenn es zu sehen ist. Abhängig nur vom
  // Typ, nicht vom Objekt: die Registry baut ihre Widgets neu, wenn sich der Stand der Module ändert, und
  // ein neues Objekt hiesse sonst neu einhängen und alles noch einmal abrufen.
  const loadKey = $derived(seen && widget ? widget.type : null);
  const component = $derived.by(() => (loadKey ? untrack(() => widget?.load()) : undefined));

  const TONE: Record<WidgetStatus['tone'], string> = {
    ok: 'bg-success',
    warning: 'bg-warning',
    error: 'bg-destructive',
    neutral: 'bg-muted-foreground/50'
  };
  /** Die große Ansicht (`detail`) - erst geladen, wenn sie aufgeht. */
  let expanded = $state(false);
  const detail = $derived(expanded ? widget?.detail?.() : undefined);
</script>

{#snippet loading()}
  <div class="space-y-2 pt-1" aria-busy="true">
    <Skeleton class="h-6 w-1/2" />
    <Skeleton class="h-4 w-3/4" />
  </div>
{/snippet}

{#snippet handle(extra: string)}
  <button
    type="button"
    class="flex size-7 cursor-grab touch-none pointer-coarse:size-9 items-center justify-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none active:cursor-grabbing {extra}"
    aria-label={t('dashboard.widget.move', { title })}
    data-drag-handle
    onpointerdown={onhandlepointerdown}
    onkeydown={onhandlekeydown}
  >
    <GripVertical class="size-4" />
  </button>
{/snippet}

{#snippet menu(extra: string)}
  <DropdownMenu.Root>
    <DropdownMenu.Trigger>
      {#snippet child({ props })}
        <Button {...props} variant="ghost" size="icon-sm" class={extra} aria-label={t('dashboard.widget.actions', { title })}>
          <Ellipsis />
        </Button>
      {/snippet}
    </DropdownMenu.Trigger>
    <DropdownMenu.Content align="end" class="w-44">
      {#if widget}
        <DropdownMenu.Label class="text-xs text-muted-foreground">{t('dashboard.widget.size')}</DropdownMenu.Label>
        {#each Object.keys(WIDGET_SIZES) as name (name)}
          {@const n = name as WidgetSizeName}
          <DropdownMenu.CheckboxItem checked={current === n} onCheckedChange={() => onsize(n)}>
            {t(`dashboard.widget.size.${n}`)}
          </DropdownMenu.CheckboxItem>
        {/each}
        {#if widget.config?.length || bare}
          <DropdownMenu.Separator />
          <DropdownMenu.Item onSelect={onconfigure}><Settings2 /> {t('dashboard.widget.settings')}</DropdownMenu.Item>
        {/if}
        <DropdownMenu.Separator />
      {/if}
      <DropdownMenu.Item variant="destructive" onSelect={onremove}><Trash2 /> {t('dashboard.widget.remove')}</DropdownMenu.Item>
    </DropdownMenu.Content>
  </DropdownMenu.Root>
{/snippet}

<Card.Root
  bind:ref={root}
  class="group/widget relative flex h-full min-h-0 flex-col gap-0 overflow-hidden py-0 transition-[box-shadow,border-color,translate] {editing
    ? 'border-dashed'
    : bare
      ? 'hover:-translate-y-0.5 hover:border-foreground/15 hover:shadow-md motion-reduce:hover:translate-y-0'
      : 'hover:border-foreground/15'} {dragging ? 'opacity-60 ring-2 ring-primary/40' : ''}"
  aria-label={title}
  role="region"
>
  {#if bare}
    {#if editing}
      <!-- Ohne Kopfzeile: Griff und Menü schweben über der Kachel. -->
      <div class="absolute top-1.5 right-1.5 z-10 flex items-center gap-0.5 rounded-lg border bg-background/85 p-0.5 shadow-xs backdrop-blur">
        {@render handle('')}
        {@render menu('')}
      </div>
    {/if}
  {:else}
    <header class="flex h-11 shrink-0 items-center gap-2 px-3.5">
      {#if editing}
        {@render handle('-ml-1.5')}
      {:else}
        <!-- Nur Schmuck: am Handy geht der Platz an den Titel, wenn Knöpfe daneben stehen. -->
        <Icon class="size-4 shrink-0 text-muted-foreground {all || widget?.detail ? 'max-sm:hidden' : ''}" />
      {/if}
      <h2 class="min-w-0 flex-1 truncate text-sm font-medium tracking-tight">{title}</h2>

      {#if widget?.sample}
        <Badge variant="outline" class="h-5 shrink-0 px-1.5 text-[0.65rem] font-normal text-muted-foreground">
          {t('dashboard.widget.sample')}
        </Badge>
      {/if}
      {#if status}
        <span class="flex shrink-0 items-center gap-1.5 text-xs text-muted-foreground" title={status.label}>
          <!-- Nur der Punkt; was er heisst, steht im Tooltip. -->
          <span class="size-2 rounded-full {TONE[status.tone]}" aria-hidden="true"></span>
          <span class="sr-only">{status.label}</span>
        </span>
      {/if}

      {#if all && !editing}
        {#if placement.w >= 4}
          <a href={all} class="flex shrink-0 items-center gap-1 rounded-md text-xs font-medium text-primary hover:underline focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
            {t('dashboard.widget.all')} <ArrowRight class="size-3.5" />
          </a>
        {:else}
          <Hint text={t('dashboard.widget.all')}>
            <Button variant="ghost" size="icon-sm" href={all} aria-label={t('dashboard.widget.all')}><ArrowRight /></Button>
          </Hint>
        {/if}
      {/if}
      {#if editing}
        {@render menu('-mr-1.5')}
      {:else if widget?.detail}
        <Hint text={t('dashboard.widget.expand')}>
          <Button variant="ghost" size="icon-sm" class="-mr-1.5" aria-label={t('dashboard.widget.expand')} onclick={() => (expanded = true)}>
            <Maximize2 />
          </Button>
        </Hint>
      {/if}
    </header>
  {/if}

  <div class="relative min-h-0 flex-1 {bare ? '' : 'px-3.5 pb-3.5'} {editing ? 'pointer-events-none select-none' : ''}">
    {#if !widget}
      <div class="flex h-full flex-col items-center justify-center gap-1.5 text-center text-sm text-muted-foreground">
        <PackageX class="size-5" />
        <p title={t('dashboard.widget.unavailable.hint')}>{t('dashboard.widget.unavailable')}</p>
      </div>
    {:else if !component}
      {@render loading()}
    {:else}
      {#await component}
        {@render loading()}
      {:then loaded}
        {#if loaded}
          {@const Widget = loaded.default}
          <svelte:boundary>
            <Widget
              {config}
              size={{ w: placement.w, h: placement.h }}
              {editing}
              report={(s) => (status = s)}
              setConfig={(patch) => onconfig({ ...(placement.config ?? {}), ...patch })}
            />
            {#snippet failed(error, reset)}
              <div class="flex h-full flex-col items-center justify-center gap-2 text-center text-sm">
                <TriangleAlert class="size-5 text-destructive" />
                <p class="text-muted-foreground">{t('dashboard.widget.failed')}</p>
                <p class="line-clamp-2 text-xs text-muted-foreground/80">{(error as Error)?.message}</p>
                <Button size="sm" variant="outline" class="pointer-events-auto" onclick={reset}>
                  <RotateCcw /> {t('dashboard.widget.retry')}
                </Button>
              </div>
            {/snippet}
          </svelte:boundary>
        {/if}
      {:catch error}
        <div class="flex h-full items-center justify-center text-sm text-destructive">
          {t('dashboard.widget.notLoaded', { error: error?.message ?? '' })}
        </div>
      {/await}
    {/if}
  </div>

  {#if editing && widget}
    <!-- Ziehen an der Ecke ändert Breite und Höhe in Rasterzellen; am Touchgerät mit einer Fläche für den
         Finger (Dashboard 1.0), sichtbar bleibt der Winkel. -->
    <span
      class="group/resize absolute right-0 bottom-0 z-10 flex size-5 cursor-se-resize touch-none items-end justify-end p-0.5 pointer-coarse:size-11"
      aria-hidden="true"
      data-resize-handle
      onpointerdown={onresizepointerdown}
    >
      <span class="size-4 rounded-br-lg border-r-2 border-b-2 border-muted-foreground/40 group-hover/resize:border-primary"></span>
    </span>
  {/if}
</Card.Root>

{#if widget?.detail}
  <!-- Die große Ansicht - dieselben Einstellungen, mehr Platz; das Modul liefert den Inhalt. -->
  <Dialog.Root bind:open={expanded}>
    <Dialog.Content class="max-h-[85vh] overflow-y-auto sm:max-w-3xl">
      <Dialog.Header>
        <Dialog.Title class="flex items-center gap-2"><Icon class="size-4 text-muted-foreground" /> {title}</Dialog.Title>
      </Dialog.Header>
      {#await detail}
        <div class="space-y-2"><Skeleton class="h-6 w-1/2" /><Skeleton class="h-24 w-full" /></div>
      {:then loaded}
        {#if loaded}
          {@const Detail = loaded.default}
          <Detail {config} close={() => (expanded = false)} />
        {/if}
      {:catch error}
        <p class="text-sm text-destructive">{t('dashboard.widget.notLoaded', { error: error?.message ?? '' })}</p>
      {/await}
    </Dialog.Content>
  </Dialog.Root>
{/if}
