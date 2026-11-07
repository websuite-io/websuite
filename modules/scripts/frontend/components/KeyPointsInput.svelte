<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { X, ChevronUp, ChevronDown, Plus } from '@lucide/svelte';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import {
    addKeyPoint,
    setKeyPoint,
    removeKeyPointAt,
    moveKeyPoint,
    MAX_KEY_POINTS,
    MAX_KEY_POINT_LENGTH
  } from '#modules/scripts/frontend/lib/keyPoints.ts';

  /**
   * Stichpunkte als geordnete Liste, nicht als Chips.
   *
   * Chips sind für Tags richtig: kurz, ungeordnet, einmalig. Hier ist die
   * Reihenfolge die Funktion - in der Übung wird von oben nach unten
   * aufgedeckt - und ein Merksatz will korrigiert werden können, ohne ihn
   * vorher zu löschen. Beides kann eine Pille mit einem X nicht, deshalb
   * bleibt `TagInput`, was es ist.
   *
   * Umsortiert wird mit Pfeilen, nicht per Ziehen wie die Abschnittsliste:
   * zwölf Zeilen in einem Formular sind so auch mit der Tastatur und auf dem
   * Handy erreichbar, ein Ablegeziel von 28 Pixeln nicht.
   */
  interface Props {
    points: string[];
    disabled?: boolean;
    onchange: (points: string[]) => void;
  }

  let { points, disabled = false, onchange }: Props = $props();

  // `Input` reicht das Ereignis weiter, ohne den Elementtyp mitzugeben - der
  // steht hier, statt in jedem der zwölf Felder.
  function edit(index: number, event: Event) {
    onchange(setKeyPoint(points, index, (event.target as HTMLInputElement).value));
  }
</script>

<div class="space-y-2">
  <!-- Auf den Index gekeyt, nicht auf den Wert: zwei gleichlautende Punkte
       sind erlaubt, und eine frisch hinzugefügte leere Zeile wäre sonst
       doppelt. -->
  {#each points as point, index (index)}
    <div class="flex items-center gap-1.5">
      <span class="w-5 shrink-0 text-right text-xs tabular-nums text-muted-foreground">
        {index + 1}.
      </span>
      <Input
        value={point}
        {disabled}
        maxlength={MAX_KEY_POINT_LENGTH}
        placeholder={t('scripts.ui.zBZuerstDenNamen')}
        spellcheck="true"
        oninput={(event) => edit(index, event)}
      />
      <div class="flex shrink-0">
        <Button
          variant="ghost"
          size="icon"
          class="h-9 w-7"
          disabled={disabled || index === 0}
          aria-label={t('scripts.c.keyPoints.up', { n: index + 1 })}
          onclick={() => onchange(moveKeyPoint(points, index, index - 1))}
        >
          <ChevronUp size={14} />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          class="h-9 w-7"
          disabled={disabled || index === points.length - 1}
          aria-label={t('scripts.c.keyPoints.down', { n: index + 1 })}
          onclick={() => onchange(moveKeyPoint(points, index, index + 1))}
        >
          <ChevronDown size={14} />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          class="h-9 w-7 text-muted-foreground"
          {disabled}
          aria-label={t('scripts.c.keyPoints.remove', { n: index + 1 })}
          onclick={() => onchange(removeKeyPointAt(points, index))}
        >
          <X size={14} />
        </Button>
      </div>
    </div>
  {/each}

  {#if points.length < MAX_KEY_POINTS}
    <Button variant="outline" size="sm" {disabled} onclick={() => onchange(addKeyPoint(points))}>
      <Plus size={13} class="mr-1.5" />
      {t('scripts.ui.stichpunktHinzufuegen')}
    </Button>
  {:else}
    <p class="text-xs text-muted-foreground">
      {t('scripts.c.keyPoints.max', { max: MAX_KEY_POINTS })}
    </p>
  {/if}
</div>
