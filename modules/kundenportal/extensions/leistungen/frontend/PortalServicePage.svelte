<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft } from '@lucide/svelte';
  import { billingKey, loadServices, money, serviceStatus, serviceTerm, type PortalService } from './services';

  /**
   * Eine Leistung, wie der Kunde sie sieht: Produkt, Preis und Zahlungsart, Laufzeit, Kündigungsfrist,
   * Stand - darunter der Platz `kundenportal.leistung` (Props `invoiceNumbers`), etwa für ihre
   * Rechnungen. Die Daten kommen aus der Liste (`/api/portal/services`); was dort nicht steht,
   * gibt es für den Kunden nicht.
   */
  let id = $derived(page.params.id ?? '');
  let services = $state<PortalService[] | null>(null);
  let failed = $state('');

  onMount(() => {
    void requireUser();
    loadServices()
      .then((rows) => (services = rows))
      .catch((e) => {
        failed = (e as Error).message;
        services = [];
      });
  });

  const service = $derived(services?.find((s) => s.id === id) ?? null);
  const status = $derived(service ? serviceStatus(service.status) : null);
</script>

<PageShell>
  <div class="space-y-8">
    <a href="/kundenportal/leistungen" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
      <ArrowLeft size={14} />{t('kundenportal.leistungen.back')}
    </a>
    {#if services === null}
      <Skeleton class="h-24 w-full" />
    {:else if failed || !service || !status}
      <p class="text-sm text-destructive">{failed || t('kundenportal.leistungen.notFound')}</p>
    {:else}
      <div class="space-y-1">
        <h1 class="text-2xl font-bold tracking-tight">{service.title}</h1>
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-muted-foreground">
          {#if service.product && service.product !== service.title}<span>{service.product}</span>{/if}
          <span class="font-medium text-foreground tabular-nums">
            {t(billingKey(service), { amount: money(service.price_net, language.locale), count: service.installments ?? 0 })}
          </span>
          {#if serviceTerm(service)}<span>{serviceTerm(service)}</span>{/if}
          {#if service.notice_months}<span>{t('kundenportal.leistungen.notice', { months: service.notice_months })}</span>{/if}
          <Badge variant={status.variant}>{t(status.key)}</Badge>
        </div>
      </div>
      <Contributions name="kundenportal.leistung" props={{ invoiceNumbers: service.invoice_numbers ?? [] }} />
    {/if}
  </div>
</PageShell>
