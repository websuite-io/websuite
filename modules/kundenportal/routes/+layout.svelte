<script lang="ts">
  // Das Layout gehört dem Modul „Kunden-Portal“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/kundenportal/frontend/components/PortalLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
