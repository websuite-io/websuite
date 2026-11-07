<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import type { AppHealthState } from '../lib/api';
  import { healthLook } from '../lib/health';

  /** Ein Punkt für den Zustand einer App, mit Tooltip - und für Vorleser mit Namen. */
  let { state, label = false }: { state: AppHealthState | undefined; label?: boolean } = $props();
  const look = $derived(healthLook(state));
</script>

{#if label}
  <span class="inline-flex items-center gap-1.5">
    <span class="size-2 shrink-0 rounded-full {look.dot}" aria-hidden="true"></span>
    <span class="text-xs text-muted-foreground">{t(look.label)}</span>
  </span>
{:else}
  <Hint text={t(look.label)}>
    <span class="size-2 shrink-0 rounded-full {look.dot}" role="img" aria-label={t(look.label)}></span>
  </Hint>
{/if}
