<!--
  Beitrag zum Formular einer Leistung (Platz `leistungen.service.invoices`): die Rechnungen der
  Organisation aus ERPNext zum Anhaken, vorgewählt die schon zugeordneten. Die Auswahl geht nach
  `values.numbers`; das Formular speichert sie. Die Buchhaltung kennt nur den Platz und seine Props,
  nicht das Modul Leistungen. Nummern, die hier nicht (mehr) stehen, bleiben zugeordnet.
  Mit `mode="card"` (die Seite einer Leistung) nur zum Lesen: eine Karte mit den zugeordneten
  Rechnungen - mit Datum, Betrag und Status, soweit bekannt; ohne zugeordnete nichts.
  Zur Wahl stehen nur Rechnungen aus der Company des Unternehmens der Leistung (`companyId`, Core
  1.3.5 Stufe 5); ohne Angabe die des gewählten Unternehmens, unter „Alle“ das Haupt-Unternehmen.
-->
<script lang="ts">
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadOrganization, money, statusKey, statusVariant, type ErpOrganization } from '../lib/api';

  let {
    organizationId,
    companyId = '',
    values,
    mode = 'form'
  }: { organizationId: string; companyId?: string; values: { numbers: string[] }; mode?: 'form' | 'card' } = $props();

  $effect(() => companies.ensure());
  /** Das Unternehmen der Leistung - nur dessen Rechnungen gehören zu ihr. */
  const company = $derived(companyId || companies.current?.id || companies.home || '');

  let data = $state<ErpOrganization | null>(null);

  $effect(() => {
    const id = organizationId;
    // Ohne das Recht „Rechnungen sehen“ (Einstellungen → Gruppen) gar nicht erst fragen - dann
    // erscheint nichts, und die Zuordnung bleibt, wie sie ist.
    if (!id || !$currentUser?.rights?.includes('erpnext.invoices')) return;
    loadOrganization(id)
      .then((result) => {
        if (id === organizationId) data = result;
      })
      .catch(() => (data = null));
  });

  /** Entwürfe und Stornierte sieht kein Kunde - sie stehen nicht zur Wahl. */
  const invoices = $derived(
    (data?.invoices ?? []).filter((invoice) => invoice.docstatus === 1 && (!company || invoice.company_id === company))
  );

  /** Die zugeordneten Rechnungen für die Karte - was ERPNext (noch) kennt, mit Angaben. */
  const assigned = $derived(values.numbers.map((number) => ({ number, invoice: (data?.invoices ?? []).find((i) => i.name === number) })));

  function toggle(number: string, on: boolean) {
    const rest = values.numbers.filter((n) => n !== number);
    values.numbers = on ? [...rest, number] : rest;
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
</script>

{#if mode === 'card'}
  {#if values.numbers.length}
    <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
      <h3 class="inline-flex items-center gap-1.5 text-sm font-medium">{t('erpnext.service.invoices')}<InfoHint text={t('erpnext.service.invoicesHint')} /></h3>
      <ul class="divide-y text-sm">
        {#each assigned as item (item.number)}
          <li class="flex items-center justify-between gap-2 py-2">
            <div class="min-w-0">
              <div class="break-all font-medium">{item.number}</div>
              {#if item.invoice}
                <div class="text-xs text-muted-foreground">
                  {date(item.invoice.posting_date)} · <span class="tabular-nums">{money(item.invoice.grand_total, item.invoice.currency, language.locale)}</span>
                </div>
              {/if}
            </div>
            {#if item.invoice}
              <Badge variant={statusVariant(item.invoice.status)}>{t(`erpnext.status.${statusKey(item.invoice.status)}`)}</Badge>
            {/if}
          </li>
        {/each}
      </ul>
    </section>
  {/if}
{:else if data}
  <div class="space-y-1.5">
    <Label class="flex items-center gap-1">{t('erpnext.service.invoices')}<InfoHint text={t('erpnext.service.invoicesHint')} /></Label>
    <!-- Was im Zwischenspeicher steht, ist wählbar - auch ohne Verbindung (etwa die Demo-Rechnungen). -->
    {#if !invoices.length}
      <p class="text-sm text-muted-foreground">{t(data.configured && data.customer ? 'erpnext.service.none' : 'erpnext.service.noCustomer')}</p>
    {:else}
      <ul class="max-h-64 divide-y overflow-y-auto rounded-md border text-sm">
        {#each invoices as invoice (invoice.name)}
          {@const id = `service-invoice-${invoice.name}`}
          <li class="flex items-center gap-3 px-3 py-2">
            <Checkbox {id} checked={values.numbers.includes(invoice.name)} onCheckedChange={(on) => toggle(invoice.name, on === true)} />
            <label for={id} class="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-1">
              <span class="min-w-0 flex-1 truncate font-medium">{invoice.name}</span>
              <span class="text-xs text-muted-foreground">{date(invoice.posting_date)}</span>
              <span class="tabular-nums">{money(invoice.grand_total, invoice.currency, language.locale)}</span>
              <Badge variant={statusVariant(invoice.status)}>{t(`erpnext.status.${statusKey(invoice.status)}`)}</Badge>
            </label>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
{/if}
