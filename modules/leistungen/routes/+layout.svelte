<script lang="ts">
  // Das Layout gehört dem Modul „Leistungen“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/leistungen/frontend/components/LeistungenLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
