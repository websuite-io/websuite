<!--
  Das Raster: zwölf Spalten, Zeilen fester Höhe, Widgets rücken nach.

  Die Reihenfolge der Liste ist die Anordnung (`lib/layout.ts`). Ziehen am Griff
  schiebt ein Widget an die Stelle des Widgets unter dem Zeiger; Ziehen an der
  Ecke ändert Breite und Höhe in ganzen Rasterzellen. Mit der Tastatur: Griff
  fokussieren, Pfeile schieben, Umschalt+Pfeile ändern die Grösse.

  Schmaler als 1024 px hat das Raster sechs, unter 640 px zwei Spalten - kleine
  Widgets stehen dort zu zweit, alles andere über die ganze Breite.

  Am Handy (Dashboard 1.0): Griff und Ecke reagieren auf den Finger (`touch-none`,
  Ecke mit großer Fläche), die Seite rollt beim Ziehen nahe am Rand von selbst
  (`edgeScroll`), und die Breite kennt dort nur halb und ganz (`resizedWidth`).
-->
<script lang="ts">
  import { tick } from 'svelte';
  import type { RegisteredWidget, WidgetSizeName } from '#core/shell/widgets.ts';
  import { WIDGET_SIZES, widgetConfig } from '#core/shell/widgets.ts';
  import WidgetShell from './WidgetShell.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import {
    configureWidget,
    edgeScroll,
    gridSpans,
    moveWidget,
    removeWidget,
    resizedWidth,
    resizeWidget,
    shiftWidget,
    type Board,
    type Placement
  } from '../lib/layout';

  interface Props {
    board: Board;
    widgets: Map<string, RegisteredWidget>;
    editing: boolean;
    onchange: (board: Board) => void;
    onconfigure: (placement: Placement) => void;
  }

  let { board, widgets, editing, onchange, onconfigure }: Props = $props();

  let grid = $state<HTMLElement | null>(null);
  let draggingId = $state<string | null>(null);
  /** Für Vorleseprogramme: was eine Tastenbewegung bewirkt hat. */
  let announcement = $state('');

  /** Derselbe Titel wie in der Kopfzeile des Widgets - für die Ansage. */
  function titleOf(p: Placement): string {
    const widget = widgets.get(p.type);
    const custom = typeof p.config?.title === 'string' ? p.config.title : '';
    return custom || widget?.label?.(widgetConfig(widget, p.config)) || (widget?.title && t(widget.title)) || p.type;
  }

  /**
   * Den Griff wieder fokussieren. Ein verschobenes Widget wandert im DOM, und
   * dabei verliert der Browser den Fokus - ohne das ginge mit der Tastatur
   * nur ein Schritt.
   */
  async function refocus(id: string) {
    await tick();
    grid?.querySelector<HTMLElement>(`[data-widget="${id}"] [data-drag-handle]`)?.focus();
  }

  // --- Ziehen ---------------------------------------------------------------

  /**
   * Rollt die Seite, solange der Zeiger nahe am oberen oder unteren Rand steht, und meldet danach die
   * letzte Stelle erneut - unter dem ruhenden Finger liegt nach dem Rollen ein anderes Widget.
   */
  function autoScroll(onmove: (x: number, y: number) => void) {
    let x = 0;
    let y = 0;
    let frame = 0;
    const loop = () => {
      const delta = edgeScroll(y, window.innerHeight);
      if (!delta) {
        frame = 0;
        return;
      }
      const before = window.scrollY;
      window.scrollBy(0, delta);
      if (window.scrollY !== before) onmove(x, y);
      frame = requestAnimationFrame(loop);
    };
    return {
      update(nx: number, ny: number) {
        x = nx;
        y = ny;
        if (!frame && edgeScroll(y, window.innerHeight)) frame = requestAnimationFrame(loop);
      },
      stop() {
        if (frame) cancelAnimationFrame(frame);
        frame = 0;
      }
    };
  }

  function startDrag(event: PointerEvent, id: string) {
    if (event.button !== 0) return;
    event.preventDefault();
    draggingId = id;
    const over = (x: number, y: number) => {
      const under = document.elementFromPoint(x, y)?.closest<HTMLElement>('[data-widget]');
      const target = under?.dataset.widget;
      if (!target || target === draggingId) return;
      const to = board.widgets.findIndex((w) => w.id === target);
      if (to >= 0) onchange(moveWidget(board, id, to));
    };
    const scroller = autoScroll(over);
    const move = (e: PointerEvent) => {
      over(e.clientX, e.clientY);
      scroller.update(e.clientX, e.clientY);
    };
    const end = () => {
      draggingId = null;
      scroller.stop();
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', end);
      window.removeEventListener('pointercancel', end);
      const index = board.widgets.findIndex((w) => w.id === id);
      const placement = board.widgets[index];
      if (placement) announcement = t('dashboard.grid.place', { title: titleOf(placement), place: index + 1, count: board.widgets.length });
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  }

  // --- Grösse ziehen ----------------------------------------------------------

  function startResize(event: PointerEvent, placement: Placement) {
    if (event.button !== 0 || !grid) return;
    event.preventDefault();
    const style = getComputedStyle(grid);
    const columns = style.gridTemplateColumns.split(' ').length;
    const gap = parseFloat(style.columnGap) || 0;
    const colStep = (grid.clientWidth - gap * (columns - 1)) / columns + gap;
    const rowStep = (parseFloat(style.gridAutoRows) || 88) + (parseFloat(style.rowGap) || 0);
    const start = { x: event.clientX, y: event.clientY + window.scrollY, w: placement.w, h: placement.h };
    const widget = widgets.get(placement.type);
    const apply = (x: number, y: number) => {
      // Am schmalen Schirm entspricht eine Spalte mehreren der zwölf - am Handy nur halb oder ganz.
      const w = resizedWidth(start.w, Math.round((x - start.x) / colStep), columns);
      const h = start.h + Math.round((y + window.scrollY - start.y) / rowStep);
      const current = board.widgets.find((p) => p.id === placement.id);
      if (current && (current.w !== w || current.h !== h)) {
        onchange(resizeWidget(board, placement.id, { w, h }, widget));
      }
    };
    const scroller = autoScroll(apply);
    const move = (e: PointerEvent) => {
      apply(e.clientX, e.clientY);
      scroller.update(e.clientX, e.clientY);
    };
    const end = () => {
      scroller.stop();
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', end);
      window.removeEventListener('pointercancel', end);
      const p = board.widgets.find((item) => item.id === placement.id);
      if (p) announcement = t('dashboard.grid.size', { title: titleOf(p), w: p.w, h: p.h });
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', end);
    window.addEventListener('pointercancel', end);
  }

  // --- Tastatur -------------------------------------------------------------

  function onKey(event: KeyboardEvent, placement: Placement) {
    const dir = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    if (!dir) return;
    event.preventDefault();
    if (event.shiftKey) {
      const horizontal = event.key === 'ArrowLeft' || event.key === 'ArrowRight';
      const size = horizontal ? { w: placement.w + dir, h: placement.h } : { w: placement.w, h: placement.h + dir };
      const next = resizeWidget(board, placement.id, size, widgets.get(placement.type));
      const p = next.widgets.find((w) => w.id === placement.id)!;
      announcement = t('dashboard.grid.size', { title: titleOf(placement), w: p.w, h: p.h });
      onchange(next);
    } else {
      const next = shiftWidget(board, placement.id, dir);
      const index = next.widgets.findIndex((w) => w.id === placement.id);
      announcement = t('dashboard.grid.place', { title: titleOf(placement), place: index + 1, count: next.widgets.length });
      onchange(next);
      void refocus(placement.id);
    }
  }

  function setSize(placement: Placement, size: WidgetSizeName) {
    const next = resizeWidget(board, placement.id, WIDGET_SIZES[size], widgets.get(placement.type));
    const p = next.widgets.find((w) => w.id === placement.id)!;
    announcement = t('dashboard.grid.size', { title: titleOf(placement), w: p.w, h: p.h });
    onchange(next);
  }

  function remove(placement: Placement) {
    announcement = t('dashboard.grid.removed', { title: titleOf(placement) });
    onchange(removeWidget(board, placement.id));
  }

  function spans(p: Placement): string {
    const s = gridSpans(p);
    return `--w12:${s.w12};--w6:${s.w6};--w2:${s.w2};--h:${s.h}`;
  }
</script>

<div bind:this={grid} class="dashboard-grid" class:editing>
  {#each board.widgets as placement (placement.id)}
    <div class="dashboard-item" data-widget={placement.id} style={spans(placement)}>
      <WidgetShell
        {placement}
        widget={widgets.get(placement.type)}
        {editing}
        dragging={draggingId === placement.id}
        onremove={() => remove(placement)}
        onsize={(size) => setSize(placement, size)}
        onconfigure={() => onconfigure(placement)}
        onconfig={(config) => onchange(configureWidget(board, placement.id, config))}
        onhandlepointerdown={(e) => startDrag(e, placement.id)}
        onhandlekeydown={(e) => onKey(e, placement)}
        onresizepointerdown={(e) => startResize(e, placement)}
      />
    </div>
  {/each}
</div>

<p class="sr-only" aria-live="polite">{announcement}</p>

<style>
  .dashboard-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    grid-auto-rows: 5.5rem;
    grid-auto-flow: row dense;
    gap: 0.75rem;
  }
  .dashboard-item {
    grid-column: span var(--w2);
    grid-row: span var(--h);
    min-width: 0;
  }
  @media (min-width: 640px) {
    .dashboard-grid {
      grid-template-columns: repeat(6, minmax(0, 1fr));
      gap: 1rem;
    }
    .dashboard-item {
      grid-column: span var(--w6);
    }
  }
  @media (min-width: 1024px) {
    .dashboard-grid {
      grid-template-columns: repeat(12, minmax(0, 1fr));
    }
    .dashboard-item {
      grid-column: span var(--w12);
    }
  }
</style>
