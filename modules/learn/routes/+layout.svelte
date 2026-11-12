<script lang="ts">
  // Das Layout gehört dem Modul „Learn“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/learn/frontend/components/LearnLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
