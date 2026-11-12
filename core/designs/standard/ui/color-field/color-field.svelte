<script lang="ts">
  import { cn } from '#core/design/utils.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { RotateCcw } from '@lucide/svelte';
  import { hexToOklch, oklchToHex, type Oklch } from '#core/design/color.ts';

  /**
   * Ein Farbfeld für ein Design-Token.
   *
   * Der Wähler des Browsers kennt nur Hex, die Tokens sind HSL-Tripel - die
   * Umrechnung steht in `core/frontend/design/color.ts`. Der Zurücksetzen-Knopf erscheint
   * nur, wenn diese Farbe tatsächlich abweicht: eine Reihe immer gleicher
   * Knöpfe sagt nichts darüber, was man schon angefasst hat.
   */

  interface Props {
    label: string;
    hint?: string;
    /** Was gerade gilt - eigener Wert oder der aus `app.css`. */
    value: Oklch | null;
    /** True, sobald dieses Token überschrieben ist. */
    overridden?: boolean;
    class?: string;
    onchange: (value: Oklch) => void;
    onreset?: () => void;
  }

  let { label, hint, value, overridden = false, class: className, onchange, onreset }: Props =
    $props();

  let hex = $derived(value ? oklchToHex(value) : '#000000');
</script>

<div class={cn('flex items-center gap-3', className)}>
  <label class="relative shrink-0 cursor-pointer">
    <input
      type="color"
      value={hex}
      onchange={(event) => {
        const next = hexToOklch(event.currentTarget.value);
        if (next) onchange(next);
      }}
      class="sr-only"
      aria-label={label}
    />
    <span
      class="block h-8 w-8 rounded-md border shadow-xs"
      style={`background-color: ${hex}`}
    ></span>
  </label>

  <div class="min-w-0 flex-1">
    <p class="truncate text-sm">{label}</p>
    {#if hint}
      <p class="truncate text-xs text-muted-foreground">{hint}</p>
    {/if}
  </div>

  {#if overridden && onreset}
    <button
      type="button"
      class="shrink-0 rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground"
      title={t('ui.colorField.reset', { label })}
      onclick={onreset}
    >
      <RotateCcw size={14} />
    </button>
  {/if}
</div>
