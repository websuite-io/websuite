import type { LucideIcon } from '@lucide/svelte';

/**
 * Eine Wahlmöglichkeit der Segmentauswahl.
 *
 * Der Hinweis ist kein Beiwerk: nicht gewählte Möglichkeiten zeigen nur ihr
 * Symbol, also ist er die einzige Stelle, an der überhaupt erklärt wird, was
 * sie bedeuten.
 */
export interface ToggleOption<V extends string> {
  value: V;
  label: string;
  /**
   * Das Symbol, das die Möglichkeit ungewählt vertritt.
   *
   * Bewusst weit typisiert: die Icons von lucide-svelte sind noch
   * Klassenkomponenten aus Svelte 4, und eine engere Angabe würde sie
   * ausschließen, ohne etwas zu gewinnen.
   */
  icon?: LucideIcon;
  /** Ohne Angabe wird die Beschriftung gezeigt. */
  hint?: string;
  disabled?: boolean;
  /** Warum sie nicht wählbar ist - ersetzt dann den Hinweis. */
  disabledHint?: string;
}
