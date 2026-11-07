<script lang="ts">
  // Das Layout gehört dem Modul „ERPNext“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/erpnext/frontend/components/ErpLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
