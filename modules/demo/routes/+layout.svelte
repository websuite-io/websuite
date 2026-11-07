<script lang="ts">
  // Das Layout gehört dem Modul „Demo“; hier steht nur, unter welcher Adresse es erscheint.
  import Layout from '#modules/demo/frontend/components/DemoLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
