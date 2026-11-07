<script lang="ts">
  // Das Layout gehört dem Modul „Server“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/libreworkspace/frontend/components/ServerLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
