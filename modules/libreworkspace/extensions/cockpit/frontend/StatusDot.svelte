<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { status, STATUS_DOT, type CockpitInfo } from './cockpit.svelte';

  /** Läuft Cockpit? Punkt mit Tooltip - die Antwort kommt von der Erweiterung auf dem Server. */
  let { info, label = false }: { info: CockpitInfo | null; label?: boolean } = $props();
  const state = $derived(status(info));
  const text = $derived(state === 'unknown' && info?.state_error ? info.state_error : t(`libreworkspace.cockpit.status.${state}`));
</script>

{#if label}
  <span class="inline-flex items-center gap-1.5 text-sm">
    <span class="size-2 shrink-0 rounded-full {STATUS_DOT[state]}" aria-hidden="true"></span>
    <span class="text-muted-foreground">{text}</span>
  </span>
{:else}
  <Hint {text}>
    <span class="size-2 shrink-0 rounded-full {STATUS_DOT[state]}" role="img" aria-label={text}></span>
  </Hint>
{/if}
