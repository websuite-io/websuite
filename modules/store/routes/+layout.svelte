<script lang="ts">
  // Das Layout gehört dem Modul „Store“; hier steht nur, unter welcher Adresse es erscheint.
  import Layout from '#modules/store/frontend/components/StoreLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
