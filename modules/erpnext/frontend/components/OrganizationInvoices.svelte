<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { FileDown, Plus } from '@lucide/svelte';
  import { companyColor } from '#core/api/companies.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { loadCustomers, loadOrganization, money, pdfUrl, setCustomer, statusKey, statusVariant, type ErpOrganization } from '../lib/api';

  /**
   * Beitrag zur Seite der Organisation im CRM (Platz `crm.organization`): ihre Rechnungen aus
   * ERPNext mit Stand und PDF - frisch geholt beim Öffnen. Ohne Zuordnung wählt ein Admin den
   * Kunden in ERPNext (Vorschlag nach Namen) oder legt ihn dort an. Der Kunde gilt für alle
   * Unternehmen (ein Customer ist in ERPNext firmenübergreifend); die Rechnungen zeigt der Server nur
   * aus den Companies der Unternehmen, die das Konto gerade sieht - unter „Alle“ mit Punkt je Unternehmen.
   */
  let { organizationId }: { organizationId: string } = $props();

  $effect(() => companies.ensure());

  let data = $state<ErpOrganization | null>(null);
  let customers = $state<{ name: string; title: string }[]>([]);
  let chosen = $state('');
  let busy = $state(false);

  $effect(() => {
    const id = organizationId;
    // Ohne das Recht „Rechnungen sehen“ (Einstellungen → Gruppen) gar nicht erst fragen.
    if (!$currentUser?.rights?.includes('erpnext.invoices')) return;
    loadOrganization(id, true)
      .then(async (result) => {
        data = result;
        if (result.configured && !result.customer && $currentUser?.is_staff) {
          const found = await loadCustomers(id).catch(() => null);
          customers = found?.customers ?? [];
          chosen = found?.suggested ?? '';
        }
      })
      .catch(() => (data = null));
  });

  async function assign(body: { customer?: string; title?: string; create?: boolean }) {
    busy = true;
    try {
      data = await setCustomer(organizationId, body);
      toast.success(t('erpnext.org.linked'));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      busy = false;
    }
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
</script>

{#if data?.configured && (data.customer || $currentUser?.is_staff)}
  <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <h2 class="text-sm font-medium">{t('erpnext.org.title')}{#if data.customer}<span class="font-normal text-muted-foreground"> · {data.customer.title}</span>{/if}</h2>
    {#if data.error}<p class="text-sm text-destructive">{data.error}</p>{/if}
    {#if !data.customer}
      <div class="flex flex-wrap items-center gap-2">
        <select class="h-9 min-w-56 flex-1 rounded-md border border-input bg-background px-3 text-sm" bind:value={chosen} aria-label={t('erpnext.org.customer')}>
          <option value="">{t('erpnext.org.choose')}</option>
          {#each customers as customer (customer.name)}<option value={customer.name}>{customer.title}</option>{/each}
        </select>
        <Button variant="outline" disabled={!chosen || busy} onclick={() => assign({ customer: chosen, title: customers.find((c) => c.name === chosen)?.title })}>
          {t('erpnext.org.link')}
        </Button>
        <Hint text={t('erpnext.org.create')}>
          <Button variant="ghost" size="icon" disabled={busy} onclick={() => assign({ create: true })} aria-label={t('erpnext.org.create')}><Plus size={16} /></Button>
        </Hint>
      </div>
    {:else if !data.invoices.length}
      <p class="text-sm text-muted-foreground">{t('erpnext.org.none')}</p>
    {:else}
      <ul class="divide-y text-sm">
        {#each data.invoices as invoice (invoice.name)}
          {@const company = companies.all ? companies.byId(invoice.company_id) : undefined}
          <li class="flex flex-wrap items-center gap-3 py-2">
            <span class="flex min-w-0 flex-1 items-center gap-2">
              {#if company}
                <Hint text={company.name}>
                  <span class="size-2 shrink-0 rounded-full" style:background-color={companyColor(company.color)} role="img" aria-label={company.name}></span>
                </Hint>
              {/if}
              <span class="truncate font-medium">{invoice.name}</span>
            </span>
            <span class="text-xs text-muted-foreground">{date(invoice.posting_date)}</span>
            <span class="tabular-nums">{money(invoice.grand_total, invoice.currency, language.locale)}</span>
            <Badge variant={statusVariant(invoice.status)}>{t(`erpnext.status.${statusKey(invoice.status)}`)}</Badge>
            <Hint text={t('erpnext.pdf')}>
              <Button variant="ghost" size="icon-sm" href={pdfUrl(invoice.name)} target="_blank" rel="noopener" aria-label={t('erpnext.pdf')}><FileDown /></Button>
            </Hint>
          </li>
        {/each}
      </ul>
    {/if}
  </section>
{/if}
