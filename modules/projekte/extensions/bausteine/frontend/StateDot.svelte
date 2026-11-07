<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { STATES, type AssetState } from './logic';

  /** Der Stand eines Bausteins als Punkt - der Name steht im Tooltip. */
  let { state }: { state: AssetState } = $props();
</script>

<Hint text={t(STATES[state].labelKey)}>
  <span class="inline-block size-2 shrink-0 rounded-full {STATES[state].dot}" role="img" aria-label={t(STATES[state].labelKey)}></span>
</Hint>
