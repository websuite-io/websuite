<!--
  Die Rechnungen einer Leistung auf ihrer Seite im Portal (Platz `kundenportal.leistung`) - die Seite
  gibt die Nummern (`invoiceNumbers`), gezeigt werden nur die, die es bei der Organisation gibt.
-->
<script lang="ts">
  import InvoiceList from './InvoiceList.svelte';

  let { invoiceNumbers = [] }: { invoiceNumbers?: string[] } = $props();
</script>

{#if invoiceNumbers.length}
  <InvoiceList numbers={invoiceNumbers} />
{/if}
