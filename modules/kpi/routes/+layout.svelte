<script lang="ts">
  // Das Layout gehört dem Modul „KPI“; hier steht nur, unter welcher Adresse es greift.
  import Layout from '#modules/kpi/frontend/components/KpiLayout.svelte';

  let { children } = $props();
</script>

<Layout {children} />
