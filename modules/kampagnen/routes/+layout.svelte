<script lang="ts">
  // Das Layout gehört dem Modul „Kampagnen“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/kampagnen/frontend/components/KampagnenLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
