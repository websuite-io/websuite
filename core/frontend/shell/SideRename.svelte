<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { cn } from '#core/design/utils.ts';
  import type { SideItem } from './sideList.ts';

  /**
   * Das Eingabefeld, wenn eine Zeile der Seitenleiste umbenannt wird (Core 1.3.8): Enter oder
   * Verlassen übernimmt, Escape bricht ab. Leer oder unverändert ändert nichts.
   */
  interface Props {
    item: SideItem;
    /** Fertig - `true`, wenn der Fokus zurück an die Zeile soll (Enter, Escape). */
    ondone: (refocus: boolean) => void;
    class?: string;
  }

  let { item, ondone, class: className = '' }: Props = $props();
  // Bewusst nur der Anfangswert: das Feld bearbeitet eine Kopie des Namens.
  // svelte-ignore state_referenced_locally
  let draft = $state(item.label);
  let finished = false;
  let input: HTMLInputElement | null = null;
  /** Schließt das Menü erst nach dem Öffnen des Felds, kann es ihm den Fokus kurz nehmen - dann zurückholen. */
  let mountedAt = 0;

  function finish(save: boolean, refocus: boolean) {
    if (finished) return;
    finished = true;
    const value = draft.trim();
    if (save && value && value !== item.label) item.onrename?.(value);
    ondone(refocus);
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key === 'Enter') {
      event.preventDefault();
      finish(true, true);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      finish(false, true);
    }
  }

  function onblur() {
    if (Date.now() - mountedAt < 400) {
      requestAnimationFrame(() => input?.focus());
      return;
    }
    finish(true, false);
  }

  function select(node: HTMLInputElement) {
    input = node;
    mountedAt = Date.now();
    requestAnimationFrame(() => {
      node.focus();
      node.select();
    });
  }
</script>

<input
  use:select
  bind:value={draft}
  maxlength={item.maxLength ?? 120}
  aria-label={t('shell.sideList.renameLabel', { name: item.label })}
  class={cn('min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none', className)}
  {onkeydown}
  {onblur}
/>
