<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';
  import { Badge } from '#design/ui/badge/index.ts';
  import { Button } from '#design/ui/button/index.ts';
  import Hint from '#design/Hint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import CustomFieldCell from '#core/design/custom-fields/CustomFieldCell.svelte';
  import {
    customFieldColumns,
    hiddenCustomColumns,
    loadCustomFieldTables,
    withCustomFields,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import { FolderOpen, Plus } from '@lucide/svelte';
  import ProductSheet from '../components/ProductSheet.svelte';
  import { loadProduct, loadProductPage } from '../lib/api';
  import { BILLINGS, billingLabelKey, formatMoney } from '../lib/billing';
  import type { Product } from '../types';

  /**
   * Der Katalog - was der Betrieb verkauft. Anlegen, ändern und deaktivieren im Sheet.
   * `?produkt=<id>` öffnet ein Produkt (der Link eines Verweis-Zusatzfelds, `Table.row_href`).
   */

  let sheetOpen = $state(false);
  let editing = $state<Product | null>(null);
  /** Nach dem Speichern neu laden: `load` liest den Zähler. */
  let reload = $state(0);

  /** Die Zusatzfelder (Core 1.3.4) - als Spalten, Filter und Sortierung. */
  let customTables = $state<CustomFieldTable[]>([]);
  let customFields = $derived(customTables.find((entry) => entry.name === 'leistungen_products')?.fields ?? []);

  onMount(async () => {
    if (!(await requireUser())) return;
    customTables = await loadCustomFieldTables().catch(() => []);
  });

  /** `?produkt=<id>`: das Produkt öffnen - und den Parameter wieder aus der Adresse nehmen. */
  let linked = $derived(page.url.searchParams.get('produkt') ?? '');
  $effect(() => {
    const id = linked;
    if (!id) return;
    void loadProduct(id)
      .then((product) => product && open(product))
      .catch(() => undefined)
      .finally(() => {
        const url = new URL(page.url.href);
        url.searchParams.delete('produkt');
        void goto(`${url.pathname}${url.search}`, { replaceState: true });
      });
  });

  let config = $derived<TableConfig>(withCustomFields<TableConfig>({
    filters: [
      { kind: 'boolean', key: 'aktiv', label: t('leistungen.products.field.active'), column: 'active' },
      { kind: 'choice', key: 'zahlungsart', label: t('leistungen.products.field.billing'), column: 'default_billing', options: BILLINGS.map((b) => ({ value: b.value, label: t(b.labelKey) })) }
    ],
    sortable: ['name', 'category', 'default_price', 'display_id'],
    defaultSort: { column: 'name', ascending: true },
    pageSize: 50
  }, customFields, language.locale, { yes: t('customFields.yes'), no: t('customFields.no') }));

  let columns = $derived([
    { id: 'name', label: t('leistungen.products.field.name'), sort: 'name' },
    { id: 'category', label: t('leistungen.products.field.category'), sort: 'category' },
    { id: 'billing', label: t('leistungen.products.field.billing') },
    { id: 'price', label: t('leistungen.products.field.price'), sort: 'default_price', class: 'text-right tabular-nums' },
    { id: 'active', label: t('leistungen.products.field.active') },
    { id: 'template', label: t('leistungen.products.field.template') },
    // Zusatzfelder - die Spalte heißt wie das Feld (`x_…`) und sortiert danach.
    ...customFieldColumns(customFields, language.locale)
  ]);

  function load(state: TableState) {
    void reload;
    return loadProductPage(state, config);
  }

  function open(product: Product | null) {
    editing = product;
    sheetOpen = true;
  }
</script>

<PageShell>
  <DataTable
    title={t('leistungen.products.title')}
    {config}
    {columns}
    {load}
    key={(product: Product) => product.id}
    storageKey="leistungen-produkte"
    defaultHidden={hiddenCustomColumns(customFields)}
    searchPlaceholder={t('leistungen.products.search')}
    onrowclick={(product: Product) => open(product)}
  >
    {#snippet actions()}
      <Button data-onboarding="leistungen.produkt-neu" onclick={() => open(null)}><Plus size={16} class="mr-1" />{t('leistungen.products.create')}</Button>
    {/snippet}
    {#snippet cell(product: Product, column: string)}
      {#if column === 'name'}
        <div class="font-medium">{product.name}</div>
        <div class="text-xs"><RecordNumber value={product.display_id} copy={false} /></div>
      {:else if column === 'category'}{product.category || '–'}
      {:else if column === 'billing'}{t(billingLabelKey(product.default_billing))}
      {:else if column === 'price'}{formatMoney(product.default_price, language.locale)}
      {:else if column === 'active'}
        <Badge variant={product.active ? 'success' : 'outline'}>{product.active ? t('leistungen.products.active') : t('leistungen.products.inactive')}</Badge>
      {:else if column === 'template'}
        {@const href = safeHref(product.template_url)}
        {#if href}
          <Hint text={t('leistungen.products.openTemplate')}>
            <Button href={href} target="_blank" rel="noopener noreferrer" size="icon-sm" variant="ghost" aria-label={t('leistungen.products.openTemplate')} onclick={(e: MouseEvent) => e.stopPropagation()}>
              <FolderOpen />
            </Button>
          </Hint>
        {:else}–{/if}
      {:else if column.startsWith('x_')}<CustomFieldCell tables={customTables} table="leistungen_products" {column} row={product} />
      {/if}
    {/snippet}
  </DataTable>
</PageShell>

<ProductSheet bind:open={sheetOpen} product={editing} onsaved={() => reload++} />
