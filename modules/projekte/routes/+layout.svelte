<script lang="ts">
  // Das Layout gehört dem Modul „Projekte“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/projekte/frontend/components/ProjekteLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
