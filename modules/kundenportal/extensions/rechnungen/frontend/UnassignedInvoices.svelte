<!--
  Rechnungen ohne Leistung unten auf der Seite „Leistungen“ (Platz `kundenportal.leistungen.unassigned`) -
  die Seite gibt die Nummern, die schon bei einer Leistung stehen (`assigned`); so verschwindet keine.
-->
<script lang="ts">
  import InvoiceList from './InvoiceList.svelte';

  let { assigned = [] }: { assigned?: string[] } = $props();
</script>

<InvoiceList exclude={assigned} />
