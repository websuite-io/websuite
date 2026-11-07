<script lang="ts">
  // Das Layout gehört dem Modul „Skript üben“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/scripts/frontend/pages/ScriptLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
