<script lang="ts">
  // Das Layout gehört dem Modul „Zugänge“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/zugaenge/frontend/components/ZugaengeLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
