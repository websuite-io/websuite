<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';
  import { Button } from '#design/ui/button/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import CustomFieldCell from '#core/design/custom-fields/CustomFieldCell.svelte';
  import {
    customFieldColumns,
    hiddenCustomColumns,
    loadCustomFieldTables,
    withCustomFields,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import { Plus } from '@lucide/svelte';
  import ServiceSheet from '../components/ServiceSheet.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import { loadServicePage } from '../lib/api';
  import { BILLINGS, STATUSES, billingLabelKey, formatMoney, servicePath } from '../lib/billing';
  import type { Service } from '../types';

  /**
   * Alle Leistungen über alle Kunden - dieselbe Datentabelle wie bei den Projekten, gefiltert am Server.
   * Eine Zeile öffnet die Seite der Leistung (`/leistungen/leistung/<id>`); angelegt wird im Sheet.
   */

  let sheetOpen = $state(false);

  /** Die Zusatzfelder (Core 1.3.4) - als Spalten, Filter und Sortierung. */
  let customTables = $state<CustomFieldTable[]>([]);
  let customFields = $derived(customTables.find((entry) => entry.name === 'leistungen_services')?.fields ?? []);

  onMount(async () => {
    if (!(await requireUser())) return;
    customTables = await loadCustomFieldTables().catch(() => []);
  });

  /** `?leistung=<id>` (die Adresse vor der eigenen Seite): dorthin weiterleiten. */
  let linked = $derived(page.url.searchParams.get('leistung') ?? '');
  $effect(() => {
    if (linked) void goto(servicePath(linked), { replaceState: true });
  });

  let config = $derived<TableConfig>(withCustomFields<TableConfig>({
    filters: [
      { kind: 'choice', key: 'status', label: t('leistungen.field.status'), column: 'status', options: STATUSES.map((s) => ({ value: s.value, label: t(s.labelKey) })) },
      { kind: 'choice', key: 'zahlungsart', label: t('leistungen.field.billing'), column: 'billing', options: BILLINGS.map((b) => ({ value: b.value, label: t(b.labelKey) })) },
      { kind: 'date', key: 'start', label: t('leistungen.field.start'), column: 'start_date' }
    ],
    sortable: ['title', 'price_net', 'status', 'start_date', 'updated_at'],
    defaultSort: { column: 'updated_at', ascending: false },
    pageSize: 50
  }, customFields, language.locale, { yes: t('customFields.yes'), no: t('customFields.no') }));

  let columns = $derived([
    { id: 'title', label: t('leistungen.field.title'), sort: 'title', class: 'font-medium' },
    { id: 'organization', label: t('leistungen.field.organization') },
    { id: 'product', label: t('leistungen.field.product') },
    { id: 'billing', label: t('leistungen.field.billing') },
    { id: 'price', label: t('leistungen.field.price'), sort: 'price_net', class: 'text-right tabular-nums' },
    { id: 'status', label: t('leistungen.field.status'), sort: 'status' },
    { id: 'start', label: t('leistungen.field.start'), sort: 'start_date' },
    { id: 'updated', label: t('leistungen.field.updated'), sort: 'updated_at' },
    // Zusatzfelder - die Spalte heißt wie das Feld (`x_…`) und sortiert danach.
    ...customFieldColumns(customFields, language.locale)
  ]);

  function load(state: TableState) {
    return loadServicePage(state, config);
  }

  /** Neue Leistung im Sheet - danach gleich ihre Seite. */
  function create() {
    sheetOpen = true;
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
</script>

<PageShell>
  <DataTable
    title={t('leistungen.title')}
    {config}
    {columns}
    {load}
    key={(service: Service) => service.id}
    storageKey="leistungen"
    defaultHidden={['updated', ...hiddenCustomColumns(customFields)]}
    searchPlaceholder={t('leistungen.search')}
    onrowclick={(service: Service) => goto(servicePath(service.id))}
  >
    {#snippet actions()}
      <Button data-onboarding="leistungen.neu" onclick={create}><Plus size={16} class="mr-1" />{t('leistungen.create')}</Button>
    {/snippet}
    {#snippet cell(service: Service, column: string)}
      {#if column === 'title'}{service.title}
      {:else if column === 'organization'}
        <a href="/crm/organisation/{service.organization_id}" class="hover:underline" onclick={(e) => e.stopPropagation()}>{service.organization_name}</a>
      {:else if column === 'product'}{service.product_name || '–'}
      {:else if column === 'billing'}
        {t(billingLabelKey(service.billing))}{#if service.billing === 'installments' && service.installments}<span class="text-muted-foreground"> · {service.installments}</span>{/if}
      {:else if column === 'price'}{formatMoney(service.price_net, language.locale)}
      {:else if column === 'status'}<StatusBadge status={service.status} />
      {:else if column === 'start'}{date(service.start_date)}
      {:else if column === 'updated'}{new Date(service.updated_at).toLocaleDateString(language.locale)}
      {:else if column.startsWith('x_')}<CustomFieldCell tables={customTables} table="leistungen_services" {column} row={service} />
      {/if}
    {/snippet}
  </DataTable>
</PageShell>

<ServiceSheet bind:open={sheetOpen} onsaved={(service) => goto(servicePath(service.id))} />
