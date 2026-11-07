<script lang="ts">
  import { onMount } from 'svelte';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import InvoiceList from './InvoiceList.svelte';
  import { loadPortalInvoiceSettings } from './invoices';

  /**
   * Alle Rechnungen der Organisation - nur, wenn ein Admin die eigene Seite eingeschaltet hat
   * (`own_page`). Sonst ein Hinweis, dass es sie nicht gibt: die Rechnungen stehen dann bei ihrer
   * Leistung (Seite „Leistungen“), offene auf der Übersicht.
   */
  let ownPage = $state<boolean | null>(null);

  onMount(async () => {
    ownPage = await loadPortalInvoiceSettings()
      .then((settings) => settings.own_page)
      .catch(() => false);
  });
</script>

<PageShell>
  <div class="space-y-8">
    <h1 class="text-2xl font-bold tracking-tight">{t('kundenportal.rechnungen.title')}</h1>
    {#if ownPage === null}
      <Skeleton class="h-16 w-full" />
    {:else if ownPage}
      <InvoiceList all />
    {:else}
      <p class="text-muted-foreground">{t('kundenportal.rechnungen.noPage')}</p>
    {/if}
  </div>
</PageShell>
