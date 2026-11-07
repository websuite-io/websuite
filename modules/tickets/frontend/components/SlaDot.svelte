<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { DOT_CLASS, roughDuration, worstState, type SlaLine } from '../lib/sla';

  /** Der Stand der Fristen als Punkt, die Zeilen im Tooltip - mit `showText` auch daneben. */
  let { lines, showText = false }: { lines: SlaLine[]; showText?: boolean } = $props();

  const worst = $derived(worstState(lines));

  function text(line: SlaLine): string {
    const d = roughDuration(line.distance);
    return t(`tickets.sla.state.${line.state}`, {
      kind: t(`tickets.sla.kind.${line.kind}`),
      time: t(`tickets.sla.unit.${d.key}`, { n: d.n })
    });
  }
  const summary = $derived(lines.map(text).join(' · '));
</script>

{#if worst}
  {#if showText}
    <ul class="space-y-1">
      {#each lines as line (line.kind)}
        <li class="flex items-center gap-2 text-xs text-muted-foreground">
          <span class="size-2 shrink-0 rounded-full {DOT_CLASS[line.state]}" aria-hidden="true"></span>{text(line)}
        </li>
      {/each}
    </ul>
  {:else}
    <Hint text={summary}>
      <span class="inline-block size-2 rounded-full {DOT_CLASS[worst]}" role="img" aria-label={summary}></span>
    </Hint>
  {/if}
{/if}
