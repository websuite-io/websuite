<script lang="ts">
  import { BaseEdge, EdgeLabel, getSmoothStepPath, type EdgeProps } from '@xyflow/svelte';
  import { Check, Trash2, Pencil } from '@lucide/svelte';
  import {
    roundedPath,
    ANSWER_ROWS_VISIBLE,
    type EdgeRoute
  } from '#modules/scripts/frontend/lib/treeLayout.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { outcomeLabelKey } from '#modules/scripts/frontend/lib/outcomes.ts';

  interface Answer {
    id: string;
    label: string;
    /** Bedeutung beim Anruf (0.11) - hier nur ein Punkt, gesetzt wird sie im Feld unter dem Baum. */
    outcome: string | null;
  }

  /** What the tree editor hands each edge through `data`. */
  interface BranchEdgeData {
    /** Alle Antworten zwischen denselben zwei Kästen: eine Linie, ein Etikett. */
    answers: Answer[];
    /** Only one answer is editable at a time, so the state lives in the editor. */
    editingId: string | null;
    onStartEdit: (branchId: string) => void;
    onRename: (branchId: string, label: string) => void;
    onDelete: (branchId: string) => void;
    onCancel: () => void;
    /** Preview mode: the answers are shown, but nothing can be changed. */
    readonly?: boolean;
    /** Die Führung aus dem Layout - gesetzt, solange beide Kästen dort stehen,
     *  wo „Anordnen" sie hingesetzt hat. Dann hat das Etikett seinen freien Platz. */
    route?: EdgeRoute | null;
  }

  let {
    id,
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    markerEnd,
    markerStart,
    style,
    data
  }: EdgeProps = $props();

  let edge = $derived(data as unknown as BranchEdgeData);

  let expanded = $state(false);
  let visible = $derived.by(() => {
    if (expanded || edge.answers.length <= ANSWER_ROWS_VISIBLE) return edge.answers;
    const shown = edge.answers.slice(0, ANSWER_ROWS_VISIBLE);
    // Die Antwort, die gerade bearbeitet wird, bleibt sichtbar.
    const editing = edge.answers.find((a) => a.id === edge.editingId);
    return editing && !shown.includes(editing) ? [...shown.slice(0, -1), editing] : shown;
  });
  let hidden = $derived(edge.answers.length - visible.length);

  function outcomeText(answer: Answer): string {
    if (!answer.outcome) return '';
    const key = outcomeLabelKey(answer.outcome);
    return `${t('scripts.outcome.label')}: ${key ? t(key) : answer.outcome}`;
  }

  // Rechtwinklig mit runden Ecken statt Kurve: passt zum Ebenen-Layout, und
  // die Mitte - wo das Etikett steht - liegt in der Lücke zwischen den Zeilen
  // statt quer über einem Kasten.
  let [path, labelX, labelY] = $derived.by(() => {
    const route = edge.route;
    if (route && route.points.length >= 2) {
      // Anfang und Ende an die echten Griffe: das Layout kennt die Höhe der
      // Kästen nur geschätzt, und seine Endpunkte liegen auf dem Rand.
      const points = [
        { x: sourceX, y: sourceY },
        ...route.points.slice(1, -1),
        { x: targetX, y: targetY }
      ];
      return [roundedPath(points, 14), route.label.x, route.label.y] as const;
    }
    const [d, x, y] = getSmoothStepPath({
      sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition,
      borderRadius: 14, offset: 24
    });
    return [d, x, y] as const;
  });

  // $state because bind:this writes it and the save button reads it back.
  let inputElement = $state<HTMLInputElement | null>(null);

  // Escape unmounts the input, and the browser still fires blur on the way
  // out - without this flag, cancelling would immediately save again.
  let cancelled = false;

  /** Seeds and focuses in one step, so no local copy of the text is needed:
   *  the input element itself holds the draft until it is committed. */
  function seed(node: HTMLInputElement, initial: string) {
    node.value = initial;
    node.focus();
    node.select();
    cancelled = false;
  }

  function commit(answer: Answer, value: string) {
    if (cancelled) return;
    const next = value.trim();
    // An empty field means "I did not mean to change this" - deleting a branch
    // is the trash button's job, never a side effect of clearing a field.
    if (!next || next === answer.label) {
      edge.onCancel();
      return;
    }
    edge.onRename(answer.id, next);
  }

  function handleKeydown(event: KeyboardEvent, answer: Answer) {
    if (event.key === 'Enter') {
      event.preventDefault();
      commit(answer, (event.currentTarget as HTMLInputElement).value);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      cancelled = true;
      edge.onCancel();
    }
  }

  /** pointerdown with preventDefault keeps the focus in the input, so the
   *  button's own click is never lost to a blur that unmounts it first. */
  function handleSave(event: PointerEvent, answer: Answer) {
    event.preventDefault();
    if (inputElement) commit(answer, inputElement.value);
  }

  function handleDelete(event: PointerEvent, answer: Answer) {
    event.preventDefault();
    cancelled = true;
    edge.onDelete(answer.id);
  }
</script>

<BaseEdge {id} {path} {markerStart} {markerEnd} {style} />

<EdgeLabel x={labelX} y={labelY} transparent>
  <!-- nodrag/nopan/nowheel: without them typing inside the canvas drags,
       pans and zooms the view instead of editing the field. -->
  <div class="answers nodrag nopan nowheel" class:multi={edge.answers.length > 1}>
    {#each visible as answer (answer.id)}
      {#if edge.editingId === answer.id && !edge.readonly}
        <span class="row editing">
          <input
            bind:this={inputElement}
            use:seed={answer.label}
            onkeydown={(event) => handleKeydown(event, answer)}
            onblur={(event) => commit(answer, event.currentTarget.value)}
            placeholder={t('scripts.ui.antwort')}
            aria-label={t('scripts.ui.antwortBearbeiten')}
          />
          <button type="button" class="icon" title={t('scripts.ui.uebernehmenEnter')} onpointerdown={(e) => handleSave(e, answer)}>
            <Check size={13} />
          </button>
          <button type="button" class="icon danger" title={t('scripts.ui.zweigLoeschen')} onpointerdown={(e) => handleDelete(e, answer)}>
            <Trash2 size={13} />
          </button>
        </span>
      {:else if edge.readonly}
        <span class="row static" title={answer.label}>
          {#if outcomeText(answer)}<span class="dot" title={outcomeText(answer)} role="img" aria-label={outcomeText(answer)}></span>{/if}
          <span class="text">{answer.label}</span>
        </span>
      {:else}
        <button
          type="button"
          class="row"
          title={answer.label ? t('scripts.c.branch.edit', { label: answer.label }) : t('scripts.ui.antwortEintragen')}
          onclick={() => edge.onStartEdit(answer.id)}
        >
          {#if outcomeText(answer)}<span class="dot" title={outcomeText(answer)} role="img" aria-label={outcomeText(answer)}></span>{/if}
          <span class="text">{answer.label || t('scripts.ui.antwortEintragen')}</span>
          <Pencil size={11} class="pencil" />
        </button>
      {/if}
    {/each}
    {#if hidden > 0}
      <button type="button" class="more" onclick={() => (expanded = true)}>
        {t('scripts.c.tree.moreAnswers', { n: hidden })}
      </button>
    {:else if expanded && edge.answers.length > ANSWER_ROWS_VISIBLE}
      <button type="button" class="more" onclick={() => (expanded = false)}>
        {t('scripts.c.tree.fewerAnswers')}
      </button>
    {/if}
  </div>
</EdgeLabel>

<style>
  /*
   * Farben als `var(--token)`: die Tokens der App sind volle oklch-Farben. Das
   * frühere `hsl(var(--token))` ergab `hsl(oklch(…))` - ungültig, die Eigenschaft
   * fiel weg, und Rand und Fläche der Antworten waren unsichtbar.
   *
   * Ein Etikett trägt alle Antworten einer Linie: eine einzelne ist eine Pille,
   * mehrere sind eine kleine Karte mit Zeilen. Die Zeilenhöhe (26 px) muss zu
   * `ANSWER_ROW_HEIGHT` in `treeLayout.ts` passen - das Layout rechnet damit.
   */
  .answers {
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 2px;
    max-width: 200px;
    padding: 2px;
    border: 1px solid var(--border);
    border-radius: 16px;
    background: color-mix(in oklch, var(--card) 92%, transparent);
    backdrop-filter: blur(6px);
    box-shadow: 0 1px 3px color-mix(in oklch, var(--foreground) 10%, transparent);
  }

  .answers.multi {
    border-radius: 12px;
  }

  .row {
    display: flex;
    align-items: center;
    gap: 5px;
    height: 22px;
    padding: 0 9px;
    border: 0;
    border-radius: 999px;
    background: transparent;
    color: var(--foreground);
    font-size: 12px;
    font-weight: 500;
    line-height: 1;
    text-align: left;
    cursor: pointer;
    transition: background 120ms, color 120ms;
  }

  .row.static {
    cursor: default;
  }

  button.row:hover {
    background: color-mix(in oklch, var(--primary) 10%, transparent);
    color: var(--primary);
  }

  .row .text {
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .dot {
    flex-shrink: 0;
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: var(--primary);
  }

  /* The pencil is a hint, not a label - it appears on hover only. */
  .row :global(.pencil) {
    flex-shrink: 0;
    opacity: 0;
    transition: opacity 120ms;
  }

  button.row:hover :global(.pencil) {
    opacity: 0.6;
  }

  .row.editing {
    padding: 0 3px 0 9px;
    background: var(--background);
    box-shadow: inset 0 0 0 1.5px var(--primary);
    cursor: default;
  }

  .row input {
    flex: 1;
    width: 11ch;
    min-width: 6ch;
    /* field-sizing grows the field with the answer where it is supported and
       is simply ignored where it is not, leaving the width above. */
    field-sizing: content;
    border: 0;
    background: transparent;
    color: inherit;
    font: inherit;
    outline: none;
  }

  .more {
    height: 22px;
    padding: 0 9px;
    border: 0;
    border-radius: 999px;
    background: transparent;
    color: var(--muted-foreground);
    font-size: 11px;
    text-align: left;
    cursor: pointer;
  }

  .more:hover {
    color: var(--foreground);
  }

  .icon {
    display: inline-flex;
    flex-shrink: 0;
    padding: 3px;
    border: 0;
    border-radius: 999px;
    background: transparent;
    color: var(--muted-foreground);
    cursor: pointer;
  }

  .icon:hover {
    background: var(--accent);
    color: var(--accent-foreground);
  }

  .icon.danger:hover {
    background: color-mix(in oklch, var(--destructive) 12%, transparent);
    color: var(--destructive);
  }
</style>
