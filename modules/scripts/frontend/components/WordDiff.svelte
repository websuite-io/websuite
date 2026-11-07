<script lang="ts">
  import { cn } from '#core/design/utils.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { WordDiffEntry } from '#modules/scripts/frontend/lib/errorDetection.ts';

  /**
   * Das Original neben dem, was getippt wurde - Wort für Wort eingefärbt.
   *
   * Stand dreimal wortgleich im Markup: in der Textübung, in der fälligen
   * Übung und in der Kette. Drei Kopien heißt: die vierte Bedeutung kommt
   * irgendwann nur in zweien an, und die Farben altern getrennt. Jetzt einmal,
   * und die vier Fälle haben Namen statt Klassenketten.
   */

  interface Props {
    entries: WordDiffEntry[];
    class?: string;
  }

  let { entries, class: className }: Props = $props();

  const TONE: Record<WordDiffEntry['type'], string> = {
    equal: 'bg-success-subtle text-success-subtle-foreground font-medium',
    wrong:
      'bg-destructive-subtle text-destructive-subtle-foreground font-semibold underline decoration-2',
    // Gestrichelt statt gefüllt: ein fehlendes Wort ist eine Lücke, kein Fehler
    // an einer Stelle, an der etwas steht.
    missing: 'border border-dashed border-destructive-border text-destructive-subtle-foreground',
    extra: 'bg-destructive-subtle text-destructive-subtle-foreground line-through'
  };

  /**
   * Was ein Wort bedeutet, in Worten - für den Tooltip und für Bildschirmleser. Die Farbe allein sagt
   * es nicht (1.0, Barrierefreiheit); dazu tragen die Fälle eigene Formen: unterstrichen, gestrichelt,
   * durchgestrichen.
   */
  function label(entry: WordDiffEntry): string {
    if (entry.type === 'wrong') return t('scripts.diff.wrong', { actual: entry.actual ?? '' });
    if (entry.type === 'missing') return t('scripts.diff.missing');
    if (entry.type === 'extra') return t('scripts.diff.extra');
    return '';
  }
</script>

<div class={cn('text-sm leading-relaxed', className)} role="status" aria-live="polite">
  {#each entries as entry, index (index)}
    <span
      class={cn('inline-block rounded px-1 py-0.5', TONE[entry.type])}
      title={label(entry) || undefined}
      >{entry.type === 'extra' ? entry.actual : entry.expected}{#if entry.type !== 'equal'}<span class="sr-only"
          > ({label(entry)})</span
        >{/if}</span
    >{' '}
  {/each}
</div>
