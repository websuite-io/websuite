<script lang="ts">
  // Das Layout gehört dem Modul „Tickets“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/tickets/frontend/components/TicketsLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
