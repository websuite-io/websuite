<script lang="ts">
  import type { Snippet } from 'svelte';
  import { onMount } from 'svelte';
  import { CornerDownRight, Maximize2, Minimize2, Minus, PanelsTopLeft, X } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as Popover from '#core/design/ui/popover/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { windowManager } from '#core/shell/windowManager.svelte.ts';
  import { goto } from '$app/navigation';
  import { modules } from '#core/shell/registry.svelte.ts';
  import { MIN_HEIGHT, MIN_WIDTH, type Area, type ManagedWindow, type Rect } from '#core/shell/windows.ts';
  import {
    availableLayouts,
    barGeometry,
    hitTest,
    restoreUnderPointer,
    sameTarget,
    zoneRect,
    type SnapTarget,
    type SnapZone
  } from '../lib/snap';
  import { snapState } from '../lib/snapState.svelte';
  import { desktopState } from '../lib/desktopState.svelte';
  import SnapThumb from './SnapThumb.svelte';

  /**
   * Ein Fenster - Rahmen, Titelleiste, verschieben, Grösse ändern, andocken.
   *
   * Übernommen aus `Window.svelte` im WebSuite-Frontend. Anders als dort liegt
   * es in der Fensterebene unter der Kopfzeile (`WindowLayer.svelte`), und die
   * Lage ist relativ zu ihr; eine Taskleiste unten gibt es nicht.
   *
   * Andocken wie unter Windows: an den linken oder rechten Rand gezogen füllt
   * das Fenster die Hälfte, an den oberen Rand maximiert es, über der Leiste
   * oben in der Mitte nimmt es einen Bereich eines Layouts. Das Rechnen steht
   * in `lib/snap.ts`, Vorschau und Leiste zeichnet `WindowLayer.svelte`.
   *
   * **Barrierefrei** (Desktop 0.4): ein nicht-modaler Dialog, benannt nach seinem Titel. Steht der
   * Fokus darin, bleibt er darin - Tab läuft vom letzten Element zum ersten zurück, auch aus dem
   * Rahmen einer Seite heraus (zwei Wächter am Anfang und Ende). Hinaus geht es mit Escape
   * (schließt), Alt+Umschalt+N (nächstes Fenster) oder Alt+Umschalt+↓ (minimieren); wohin der
   * Fokus danach geht, entscheidet `WindowLayer.svelte`.
   */
  let { win, children }: { win: ManagedWindow; children: Snippet } = $props();
  let action = $derived(windowManager.action(win.id));

  /** Unter `sm` ist ein verschiebbares Fenster unbrauchbar - dort immer Vollbild. */
  let floating = $state(true);
  onMount(() => {
    const media = window.matchMedia('(min-width: 640px)');
    const apply = () => (floating = media.matches);
    apply();
    media.addEventListener('change', apply);
    return () => media.removeEventListener('change', apply);
  });

  const fullscreen = $derived(win.state === 'maximized' || !floating);

  /** Wohin ein Klick auf den Titel führt: die Adresse der Seite, im neuen Tab. */
  const target = $derived(
    typeof win.params.url === 'string' ? win.params.url : typeof win.params.href === 'string' ? win.params.href : null
  );

  let section = $state<HTMLElement | null>(null);
  const uid = $props.id();
  const titleId = `desktop-window-title-${uid}`;

  /** Steht der Fokus im Fenster? Nur dann fangen die Wächter ihn - sonst erreicht Tab sie gar nicht. */
  let innen = $state(false);
  const FOCUSABLE =
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), iframe, [tabindex]:not([tabindex="-1"])';

  function bedienbar(): HTMLElement[] {
    if (!section) return [];
    return [...section.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(
      (el) => !el.hasAttribute('data-focus-guard') && el.getClientRects().length > 0
    );
  }

  /** Ein Wächter bekommt den Fokus: zum anderen Ende des Fensters. */
  function waechter(anfang: boolean) {
    const liste = bedienbar();
    const ziel = anfang ? liste.at(-1) : liste[0];
    (ziel ?? section)?.focus();
  }

  function fokusRaus(event: FocusEvent) {
    const next = event.relatedTarget as Node | null;
    if (!next || !section?.contains(next)) innen = false;
  }

  const moving = $derived(desktopState.moving === win.id);

  /** Die Fläche der Fenster (die Ebene) - auf ihr rechnen alle Lagen. */
  function areaBox(): DOMRect | null {
    return section?.parentElement?.getBoundingClientRect() ?? null;
  }

  function areaOf(box: DOMRect): Area {
    return { width: box.width, height: box.height };
  }

  type Handle = 'n' | 's' | 'e' | 'w' | 'ne' | 'nw' | 'se' | 'sw';
  type Gesture = {
    pointerId: number;
    mode: 'move' | Handle;
    startX: number;
    startY: number;
    start: Rect;
    /** Gesetzt, sobald der Zeiger weit genug wandert, um als Ziehen zu gelten. */
    moved: boolean;
    /** Begonnen auf dem Titel, der zugleich ein Link ist. */
    onTitle: boolean;
  };

  /** Darunter ist eine Geste ein Antippen, kein Ziehen. */
  const DRAG_THRESHOLD = 4;

  function openTarget() {
    if (target) window.open(target, '_blank', 'noreferrer');
  }

  let gesture: Gesture | null = null;
  /**
   * Läuft gerade ein Ziehen oder Grössenändern? Dann folgt das Fenster dem Zeiger
   * sofort; sonst gleitet es (Andocken, Maximieren, Wiederherstellen).
   */
  let handling = $state(false);

  function current(): Rect {
    return { x: win.x, y: win.y, width: win.width, height: win.height };
  }

  /**
   * An einem Bereich andocken oder maximieren. `restore` ist die freie Lage,
   * die Wiederherstellen bzw. Wegziehen zurückbringt.
   */
  function snapTo(snapTarget: SnapTarget, restore: Rect, area: Area) {
    if (snapTarget.layout === 'maximize') {
      delete snapState.snapped[win.id];
      // Erst die freie Lage, dann maximieren: so merkt sich der Core sie als `restore`.
      windowManager.setGeometry(win.id, restore);
      windowManager.toggleMaximize(win.id);
      return;
    }
    const zone: SnapZone = { layout: snapTarget.layout, zone: snapTarget.zone };
    snapState.snapped[win.id] = { zone, restore };
    windowManager.setGeometry(win.id, zoneRect(zone, area));
  }

  /** Die freie Lage des Fensters, egal ob es gerade angedockt oder maximiert ist. */
  function freeRect(): Rect {
    const snapped = snapState.snapped[win.id];
    if (snapped) return snapped.restore;
    if (win.state === 'maximized' && win.restore) return win.restore;
    return current();
  }

  /**
   * Ein angedocktes oder maximiertes Fenster wird weggezogen: alte Grösse
   * zurück, der Zeiger bleibt an derselben Stelle der Titelleiste.
   */
  function detach(event: PointerEvent, box: DOMRect) {
    if (!gesture) return;
    const area = areaOf(box);
    const pointer = { x: event.clientX - box.left, y: event.clientY - box.top };
    const shown: Rect =
      win.state === 'maximized' ? { x: 0, y: 0, width: area.width, height: area.height } : current();
    const size = freeRect();
    delete snapState.snapped[win.id];
    if (win.state === 'maximized') windowManager.toggleMaximize(win.id);
    windowManager.setGeometry(win.id, restoreUnderPointer(shown, size, pointer));
    gesture.start = current();
    gesture.startX = event.clientX;
    gesture.startY = event.clientY;
  }

  // Pointer Events statt mousemove: eine Schnittstelle für Maus, Finger und
  // Stift, und setPointerCapture hält die Ereignisse bei diesem Element, auch
  // wenn der Zeiger davonläuft - der übliche Grund, warum ein Ziehen hängen bleibt.
  function begin(event: PointerEvent, mode: 'move' | Handle) {
    // Am Handy (Vollbild) zieht nichts; ein maximiertes Fenster nur an der Titelleiste.
    if (!floating || event.button !== 0) return;
    if (win.state === 'maximized' && mode !== 'move') return;
    // Die Knöpfe sitzen in der Titelleiste. Ohne diese Ausnahme leitete der
    // Capture ihr pointerup um, und Minimieren, Maximieren, Schliessen täten nichts.
    const el = event.target as HTMLElement;
    if (el.closest('[data-no-drag]')) return;

    event.preventDefault();
    windowManager.focus(win.id);
    handling = true;
    gesture = {
      pointerId: event.pointerId,
      mode,
      startX: event.clientX,
      startY: event.clientY,
      start: current(),
      moved: false,
      onTitle: el.closest('[data-window-title]') !== null
    };
    (event.currentTarget as Element).setPointerCapture(event.pointerId);
  }

  function move(event: PointerEvent) {
    if (!gesture || event.pointerId !== gesture.pointerId) return;
    if (
      Math.abs(event.clientX - gesture.startX) > DRAG_THRESHOLD ||
      Math.abs(event.clientY - gesture.startY) > DRAG_THRESHOLD
    ) {
      gesture.moved = true;
    }

    if (gesture.mode === 'move') {
      const box = areaBox();
      const docked = win.state === 'maximized' || snapState.snapped[win.id] !== undefined;
      // Ein angedocktes Fenster löst sich erst, wenn wirklich gezogen wird -
      // sonst spränge es schon beim Doppelklick auf die Titelleiste.
      if (docked && (!gesture.moved || !box)) return;
      if (docked && box) detach(event, box);

      const start = gesture.start;
      windowManager.setGeometry(win.id, {
        x: start.x + event.clientX - gesture.startX,
        y: start.y + event.clientY - gesture.startY
      });

      if (gesture.moved && box) {
        const area = areaOf(box);
        const pointer = { x: event.clientX - box.left, y: event.clientY - box.top };
        const layouts = availableLayouts(area);
        const bar = snapState.drag?.bar ?? (layouts.length ? barGeometry(area, layouts) : null);
        const hit = hitTest(pointer, area, bar);
        if (!snapState.drag || snapState.drag.id !== win.id) {
          snapState.drag = { id: win.id, target: hit, bar };
        } else if (!sameTarget(snapState.drag.target, hit)) {
          snapState.drag.target = hit;
        }
      }
      return;
    }

    const dx = event.clientX - gesture.startX;
    const dy = event.clientY - gesture.startY;
    const start = gesture.start;
    const handle = gesture.mode;
    let width = start.width;
    let height = start.height;
    if (handle.includes('e')) width = start.width + dx;
    if (handle.includes('w')) width = start.width - dx;
    if (handle.includes('s')) height = start.height + dy;
    if (handle.includes('n')) height = start.height - dy;
    width = Math.max(MIN_WIDTH, width);
    height = Math.max(MIN_HEIGHT, height);
    // Den Ursprung aus der begrenzten Grösse ableiten - so bleibt die
    // gegenüberliegende Kante stehen, statt dass das Fenster an der Mindestgrösse rutscht.
    const x = handle.includes('w') ? start.x + start.width - width : start.x;
    const y = handle.includes('n') ? start.y + start.height - height : start.y;
    // Wer die Grösse von Hand ändert, löst das Andocken.
    if (gesture.moved) delete snapState.snapped[win.id];
    windowManager.setGeometry(win.id, { x, y, width, height });
  }

  function end(event: PointerEvent) {
    if (!gesture || event.pointerId !== gesture.pointerId) return;
    (event.currentTarget as Element).releasePointerCapture?.(gesture.pointerId);
    const tappedTitle = gesture.mode === 'move' && !gesture.moved && gesture.onTitle;
    const drop = snapState.drag?.id === win.id ? snapState.drag.target : null;
    const box = areaBox();
    if (event.type === 'pointerup' && gesture.mode === 'move' && gesture.moved && drop && box) {
      snapTo(drop, gesture.start, areaOf(box));
    }
    if (snapState.drag?.id === win.id) snapState.drag = null;
    gesture = null;
    handling = false;
    if (tappedTitle) openTarget();
  }

  // Das Menü mit den Layouts am Maximieren-Knopf - wie unter Windows 11 beim
  // Überfahren mit der Maus. Am Finger gibt es kein Überfahren; dort zieht man.
  let layoutsOpen = $state(false);
  let maxAnchor = $state<HTMLElement | null>(null);
  let hoverTimer: ReturnType<typeof setTimeout> | undefined;
  let menuArea = $state<Area | null>(null);
  const menuItems = $derived(menuArea ? barGeometry(menuArea, availableLayouts(menuArea)).items : []);

  function hoverIn(event: PointerEvent) {
    if (event.pointerType !== 'mouse') return;
    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => {
      const box = areaBox();
      menuArea = box ? areaOf(box) : null;
      if (menuItems.length) layoutsOpen = true;
    }, 500);
  }

  function hoverOut() {
    clearTimeout(hoverTimer);
    hoverTimer = setTimeout(() => (layoutsOpen = false), 250);
  }

  function pick(zone: SnapZone) {
    clearTimeout(hoverTimer);
    layoutsOpen = false;
    const box = areaBox();
    if (!box) return;
    const restore = freeRect();
    if (win.state === 'maximized') windowManager.toggleMaximize(win.id);
    snapTo(zone, restore, areaOf(box));
    windowManager.focus(win.id);
  }

  const handles: { handle: Handle; class: string }[] = [
    { handle: 'n', class: 'top-0 right-2 left-2 h-1.5 cursor-ns-resize' },
    { handle: 's', class: 'right-2 bottom-0 left-2 h-1.5 cursor-ns-resize' },
    { handle: 'w', class: 'top-2 bottom-2 left-0 w-1.5 cursor-ew-resize' },
    { handle: 'e', class: 'top-2 right-0 bottom-2 w-1.5 cursor-ew-resize' },
    { handle: 'nw', class: 'top-0 left-0 size-3 cursor-nwse-resize' },
    { handle: 'ne', class: 'top-0 right-0 size-3 cursor-nesw-resize' },
    { handle: 'sw', class: 'bottom-0 left-0 size-3 cursor-nesw-resize' },
    { handle: 'se', class: 'right-0 bottom-0 size-3 cursor-nwse-resize' }
  ];
  /** Der Inhalt - darin der Rahmen einer Seite der App. */
  let inhalt = $state<HTMLDivElement | null>(null);

  /** Nur Fenster mit einer Seite der App können eine normale Seite werden, keine fremden Adressen. */
  const alsSeiteMoeglich = $derived(
    modules.windows.some((w) => w.kind === win.kind && w.opensPages) && typeof win.params.href === 'string'
  );

  /** Wo die Seite im Fenster gerade steht - auch nach Klicks darin; sonst die, mit der es aufging. */
  function aktuelleSeite(): string {
    try {
      const ort = inhalt?.querySelector('iframe')?.contentWindow?.location;
      if (ort && ort.origin === location.origin) return ort.pathname + ort.search + ort.hash;
    } catch {
      // Fremder Rahmen - dann die Adresse beim Öffnen.
    }
    return String(win.params.href);
  }

  function alsSeite() {
    const ziel = aktuelleSeite();
    // Nur Pfade der App, nie eine fremde Adresse.
    if (!ziel.startsWith('/') || ziel.startsWith('//')) return;
    windowManager.close(win.id);
    void goto(ziel);
  }
</script>

<div
  bind:this={section}
  data-window-id={win.id}
  class="text-card-foreground pointer-events-auto absolute flex flex-col overflow-hidden border shadow-2xl outline-none
    {moving ? 'ring-primary ring-2' : ''}
    animate-pop-in motion-reduce:animate-none
    {handling ? '' : 'transition-[left,top,width,height] duration-200 ease-out motion-reduce:transition-none'}
    {fullscreen ? 'inset-0 rounded-none' : 'rounded-xl'}"
  style={fullscreen
    ? `z-index:${win.z}`
    : `left:${win.x}px; top:${win.y}px; width:${win.width}px; height:${win.height}px; z-index:${win.z}`}
  onpointerdown={() => windowManager.focus(win.id)}
  onfocusin={() => (innen = true)}
  onfocusout={fokusRaus}
  role="dialog"
  aria-modal="false"
  aria-labelledby={titleId}
  tabindex="-1"
>
  <!-- Wächter: holt Tab vom Ende an den Anfang und Umschalt+Tab vom Anfang ans Ende. -->
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <span data-focus-guard tabindex={innen ? 0 : -1} class="sr-only" onfocus={() => waechter(true)}></span>
  <!-- Dasselbe Milchglas wie die Kopfzeile der App (`core/frontend/shell/Shell.svelte`):
       das Fenster hat deshalb keinen eigenen Hintergrund, nur sein Inhalt. -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <header
    class="bar-surface flex shrink-0 items-center justify-between gap-1.5 border-b px-2 py-1 {floating
      ? 'cursor-grab active:cursor-grabbing'
      : ''}"
    onpointerdown={(e) => begin(e, 'move')}
    onpointermove={move}
    onpointerup={end}
    onpointercancel={end}
    ondblclick={() => floating && windowManager.toggleMaximize(win.id)}
  >
    <div class="flex min-w-0 items-center gap-1.5">
    {#if target}
      <button
        type="button"
        id={titleId}
        data-window-title
        title={t('desktop.window.openInTab', { url: target })}
        onkeydown={(event) => {
          if (event.key === 'Enter' || event.key === ' ') {
            event.preventDefault();
            openTarget();
          }
        }}
        class="hover:text-foreground min-w-0 truncate text-left text-xs font-medium select-none"
      >
        {t(win.title)}
      </button>
    {:else}
      <span id={titleId} class="truncate text-xs font-medium select-none">{t(win.title)}</span>
    {/if}
    {#if action}
      <!-- Ein Knopf der Fensterart (`setAction`), etwa „Zu API-Schlüssel springen“. Hervorgehoben,
           wenn die Seite im Fenster gewechselt hat - dann ist man womöglich nicht mehr dort. -->
      <Button
        data-no-drag
        variant={action.highlight ? 'secondary' : 'ghost'}
        size="xs"
        class="h-6 shrink-0 {action.highlight ? 'ring-primary/40 ring-1' : 'text-muted-foreground'}"
        onclick={() => action?.run()}
      >
        <CornerDownRight />
        {action.label}
      </Button>
    {/if}
    </div>

    <div class="flex shrink-0 items-center gap-1">
      <Button
        variant="ghost"
        size="icon"
        class="size-6"
        data-no-drag
        aria-label={t('desktop.window.minimize')}
        onclick={() => windowManager.minimize(win.id)}
      >
        <Minus class="size-3.5" />
      </Button>
      {#if alsSeiteMoeglich}
        <!-- Vom Fenster zur normal geöffneten Seite; zurück geht es am Reiter („Als Fenster öffnen“). -->
        <Button
          variant="ghost"
          size="icon"
          class="size-6"
          data-no-drag
          title={t('desktop.window.toPage')}
          aria-label={t('desktop.window.toPage')}
          onclick={alsSeite}
        >
          <PanelsTopLeft class="size-3.5" />
        </Button>
      {/if}
      {#if floating}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <span
          bind:this={maxAnchor}
          class="inline-flex"
          data-no-drag
          onpointerenter={hoverIn}
          onpointerleave={hoverOut}
        >
          <Button
            variant="ghost"
            size="icon"
            class="size-6"
            aria-label={win.state === 'maximized' ? t('desktop.window.restore') : t('desktop.window.maximize')}
            onclick={() => {
              clearTimeout(hoverTimer);
              layoutsOpen = false;
              windowManager.toggleMaximize(win.id);
            }}
          >
            {#if win.state === 'maximized'}
              <Minimize2 class="size-3.5" />
            {:else}
              <Maximize2 class="size-3.5" />
            {/if}
          </Button>
        </span>
        <Popover.Root bind:open={layoutsOpen}>
          <Popover.Content
            customAnchor={maxAnchor}
            side="bottom"
            align="end"
            class="w-auto flex-row gap-1.5 p-1.5"
            aria-label={t('desktop.snap.layouts')}
            onOpenAutoFocus={(event) => event.preventDefault()}
            onpointerenter={() => clearTimeout(hoverTimer)}
            onpointerleave={hoverOut}
          >
            {#each menuItems as item (item.layout)}
              <SnapThumb {item} onpick={(zone) => pick({ layout: item.layout, zone })} />
            {/each}
          </Popover.Content>
        </Popover.Root>
      {/if}
      <Button
        variant="ghost"
        size="icon"
        class="hover:bg-destructive size-6 hover:text-white"
        data-no-drag
        aria-label={t('desktop.window.close')}
        onclick={() => windowManager.close(win.id)}
      >
        <X class="size-3.5" />
      </Button>
    </div>
  </header>

  <div bind:this={inhalt} class="bg-card relative min-h-0 flex-1 overflow-auto">
    {@render children()}
    {#if moving}
      <!-- Mit der Tastatur verschieben (Alt+Umschalt+M): was die Tasten jetzt tun. -->
      <div class="bar-surface absolute inset-x-0 top-0 border-b px-3 py-2 text-xs font-medium" aria-hidden="true">
        {t('desktop.window.moving')}
      </div>
    {/if}
  </div>

  {#if !fullscreen}
    {#each handles as { handle, class: position } (handle)}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div
        class="absolute {position}"
        onpointerdown={(e) => begin(e, handle)}
        onpointermove={move}
        onpointerup={end}
        onpointercancel={end}
      ></div>
    {/each}
  {/if}
  <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
  <span data-focus-guard tabindex={innen ? 0 : -1} class="sr-only" onfocus={() => waechter(false)}></span>
</div>
