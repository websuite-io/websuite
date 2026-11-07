<script lang="ts">
  // Das Layout gehört dem Core (eigene Tabellen); hier steht nur, unter welcher Adresse es greift.
  import Layout from '#core/platform/custom-tables/DataLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
