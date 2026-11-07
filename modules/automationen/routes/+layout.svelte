<script lang="ts">
  // Das Layout gehört dem Modul „Automationen“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/automationen/frontend/components/AutomationLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
