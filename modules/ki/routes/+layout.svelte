<script lang="ts">
  // Das Layout gehört dem Modul „KI“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/ki/frontend/components/KiLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
