<script lang="ts">
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import * as Table from '#core/design/ui/table/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { FileDown } from '@lucide/svelte';
  import { companyColor } from '#core/api/companies.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { loadOpenItems, money, pdfUrl, statusKey, statusVariant, type ErpInvoice } from '../lib/api';

  /**
   * Offene Posten über alle Kunden - gebuchte Rechnungen mit Restbetrag, älteste Fälligkeit zuerst.
   * Der Server gibt nur die des gewählten Unternehmens heraus (Umschalter in der Kopfzeile); unter
   * „Alle“ alle sichtbaren, dann mit Spalte „Unternehmen“ (Core 1.3.5, Stufe 5).
   */
  $effect(() => companies.ensure());
  let invoices = $state<ErpInvoice[] | null>(null);
  let failed = $state('');

  onMount(async () => {
    if (!(await requireUser())) return;
    try {
      const rows = (await loadOpenItems()).invoices;
      invoices = rows.sort((a, b) => (a.due_date ?? '').localeCompare(b.due_date ?? ''));
    } catch (e) {
      failed = (e as Error).message;
    }
  });

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
  let total = $derived(
    (invoices ?? []).reduce((sum, i) => sum + Number(i.outstanding_amount), 0)
  );
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-baseline justify-between gap-3">
      <h1 class="text-2xl font-bold tracking-tight">{t('erpnext.open.title')}</h1>
      {#if invoices?.length}<p class="text-sm text-muted-foreground tabular-nums">{t('erpnext.open.total', { amount: money(String(total), invoices[0].currency, language.locale) })}</p>{/if}
    </div>
    {#if failed}
      <p class="text-sm text-destructive">{failed}</p>
    {:else if !invoices}
      <Skeleton class="h-40 w-full" />
    {:else if !invoices.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('erpnext.open.none')}</div>
    {:else}
      <div class="overflow-x-auto rounded-lg border bg-card">
        <Table.Root>
          <Table.Header>
            <Table.Row>
              <Table.Head>{t('erpnext.field.invoice')}</Table.Head>
              <Table.Head>{t('erpnext.field.organization')}</Table.Head>
              {#if companies.all}<Table.Head>{t('erpnext.field.company')}</Table.Head>{/if}
              <Table.Head>{t('erpnext.field.due')}</Table.Head>
              <Table.Head class="text-right">{t('erpnext.field.outstanding')}</Table.Head>
              <Table.Head>{t('erpnext.field.status')}</Table.Head>
              <Table.Head><span class="sr-only">PDF</span></Table.Head>
            </Table.Row>
          </Table.Header>
          <Table.Body>
            {#each invoices as invoice (invoice.name)}
              <Table.Row>
                <Table.Cell class="font-medium">{invoice.name}</Table.Cell>
                <Table.Cell><a href="/crm/organisation/{invoice.organization_id}" class="hover:underline">{invoice.organization_name}</a></Table.Cell>
                {#if companies.all}
                  {@const company = companies.byId(invoice.company_id)}
                  <Table.Cell>
                    <span class="inline-flex items-center gap-2">
                      <span class="size-2 shrink-0 rounded-full" style:background-color={companyColor(company?.color)} aria-hidden="true"></span>
                      {company?.name ?? '–'}
                    </span>
                  </Table.Cell>
                {/if}
                <Table.Cell>{date(invoice.due_date)}</Table.Cell>
                <Table.Cell class="text-right tabular-nums">{money(invoice.outstanding_amount, invoice.currency, language.locale)}</Table.Cell>
                <Table.Cell><Badge variant={statusVariant(invoice.status)}>{t(`erpnext.status.${statusKey(invoice.status)}`)}</Badge></Table.Cell>
                <Table.Cell>
                  <Hint text={t('erpnext.pdf')}>
                    <Button variant="ghost" size="icon-sm" href={pdfUrl(invoice.name)} target="_blank" rel="noopener" aria-label={t('erpnext.pdf')}><FileDown /></Button>
                  </Hint>
                </Table.Cell>
              </Table.Row>
            {/each}
          </Table.Body>
        </Table.Root>
      </div>
    {/if}
  </div>
</PageShell>
