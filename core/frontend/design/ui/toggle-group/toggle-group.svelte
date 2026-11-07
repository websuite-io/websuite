<script lang="ts" generics="T extends string">
  import type { ToggleOption } from './types';
  import Hint from '#core/design/Hint.svelte';
  import SelectionPill from '#core/design/SelectionPill.svelte';

  /**
   * Eine Auswahl aus wenigen festen Möglichkeiten - und zwar leise.
   *
   * Nur die gewählte Möglichkeit trägt ihre Beschriftung; die übrigen stehen
   * als Symbol da. Eine Reihe aus drei ausgeschriebenen Knöpfen sagt bei
   * jedem Blick dasselbe, obwohl nur eine davon gerade gilt - und in einer
   * Seitenleiste mit vier solchen Reihen ist das die halbe Fläche.
   *
   * Was dabei verloren geht, holt der Tooltip zurück: was ein Symbol bedeutet
   * steht da, sobald man darauf zeigt. Ohne ihn wäre das hier eine Ratespiel-
   * Oberfläche, deshalb ist die Erklärung Pflicht und nicht Zierde.
   *
   * Gestaltet wie jeder Umschalter (`SelectionPill`): die gewählte Möglichkeit hell hinterlegt in
   * einer Pille mit Rand, die beim Wechsel gleitet; die übrigen ohne Rand, nur grau - nicht in der
   * Akzentfarbe, damit sie neben dem einen primären Knopf der Ansicht nicht mit ihm wetteifert.
   */
  interface Props {
    options: ToggleOption<T>[];
    value: T;
    onchange: (value: T) => void;
    disabled?: boolean;
    /** Beschriftung der Gruppe, für Screenreader. */
    label: string;
  }

  let { options, value, onchange, disabled = false, label }: Props = $props();

  function hintFor(option: ToggleOption<T>): string {
    if (option.disabled && option.disabledHint) return option.disabledHint;
    return option.hint ?? option.label;
  }
</script>

<div class="relative flex flex-wrap items-center gap-1" role="group" aria-label={label}>
  <SelectionPill />
  {#each options as option (option.value)}
    {@const selected = option.value === value}
    <!-- Ohne Symbol bliebe ein leerer Knopf übrig, also trägt der dann immer
         seine Beschriftung. -->
    {@const showsLabel = selected || !option.icon}
    <Hint text={hintFor(option)}>
      <button
        type="button"
        disabled={disabled || option.disabled}
        aria-pressed={selected}
        aria-label={showsLabel ? undefined : option.label}
        class="relative flex h-8 items-center justify-center gap-1.5 rounded-full text-sm transition-colors disabled:cursor-not-allowed disabled:opacity-50
          {showsLabel ? 'px-3' : 'w-8'}
          {selected ? 'font-medium text-foreground' : 'text-muted-foreground hover:text-foreground'}"
        onclick={() => onchange(option.value)}
      >
        {#if option.icon}
          {@const Icon = option.icon}
          <Icon size={14} class="shrink-0" />
        {/if}
        {#if showsLabel}{option.label}{/if}
      </button>
    </Hint>
  {/each}
</div>
