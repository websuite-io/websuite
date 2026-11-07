<script lang="ts">
  // Die Hülle gehört dem Core; welche Module darin erscheinen, sagt das Produkt.
  import Shell from '#core/shell/Shell.svelte';
  import { registerModules } from '../modules';

  let { children } = $props();
</script>

<Shell {registerModules}>{@render children()}</Shell>
