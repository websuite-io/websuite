<script lang="ts">
  // Das Layout gehört dem Modul „CRM“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/crm/frontend/components/CrmLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
