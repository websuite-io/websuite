<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { Plus } from '@lucide/svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import CustomFieldCell from '#core/design/custom-fields/CustomFieldCell.svelte';
  import {
    customFieldColumns,
    hiddenCustomColumns,
    loadCustomFieldTables,
    withCustomFields,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import { listKey, tableHref } from '#core/api/customTables.ts';
  import { customTables } from './customTablesState.svelte.ts';
  import RecordSheet from './RecordSheet.svelte';
  import { loadRecordPage, type CustomRecordRow } from './records';

  /**
   * Die Liste einer eigenen Tabelle (`/daten/<slug>`): Nummer, die Felder als Spalten, Filter und
   * Sortierung danach, Ansichten (`list` = Name der Tabelle), „Neu“ für Konten mit Schreibrecht.
   * Die Datentabelle liest über `/api/db/t_<slug>` - mit den Gruppen der Tabelle am Server.
   */

  const slug = $derived(page.params.slug ?? '');
  const table = $derived(customTables.bySlug(slug));
  let fieldTables = $state<CustomFieldTable[]>([]);
  let ready = $state(false);
  let sheetOpen = $state(false);
  let reload = $state(0);

  onMount(async () => {
    if (!(await requireUser())) return;
    await customTables.load();
    fieldTables = await loadCustomFieldTables().catch(() => []);
    ready = true;
  });

  const fields = $derived(fieldTables.find((entry) => entry.name === table?.name)?.fields ?? []);

  const config = $derived<TableConfig>(
    withCustomFields<TableConfig>(
      { filters: [], sortable: ['number', 'created_at', 'updated_at'], defaultSort: { column: 'number', ascending: false }, pageSize: 50 },
      fields,
      language.locale,
      { yes: t('customFields.yes'), no: t('customFields.no') }
    )
  );

  const columns = $derived([
    { id: 'display_id', label: t('data.column.number'), sort: 'number' },
    ...customFieldColumns(fields, language.locale),
    { id: 'updated_at', label: t('data.column.updated'), sort: 'updated_at' }
  ]);

  function load(state: TableState) {
    void reload;
    return loadRecordPage(table!.name, state, config);
  }

  const date = (iso: string) => new Date(iso).toLocaleDateString(language.locale);
</script>

<PageShell>
  {#if !ready}
    <Skeleton class="h-40 w-full" />
  {:else if !table}
    <p class="text-muted-foreground">{t('data.notFound')}</p>
  {:else}
    {#key table.name}
      <DataTable
        title={table.plural}
        {config}
        {columns}
        {load}
        key={(row: CustomRecordRow) => row.id}
        storageKey={listKey(table)}
        defaultHidden={hiddenCustomColumns(fields)}
        searchPlaceholder={t('data.search')}
        onrowclick={(row: CustomRecordRow) => goto(tableHref(table, row.id))}
      >
        {#snippet actions()}
          {#if table.can_write}
            <Button onclick={() => (sheetOpen = true)}><Plus size={16} class="mr-1" />{t('data.create')}</Button>
          {/if}
        {/snippet}
        {#snippet cell(row: CustomRecordRow, column: string)}
          {#if column === 'display_id'}
            <a href={tableHref(table, row.id)} class="font-medium tabular-nums hover:underline" onclick={(e) => e.stopPropagation()}>{row.display_id}</a>
          {:else if column === 'updated_at'}<span class="tabular-nums text-muted-foreground">{date(row.updated_at)}</span>
          {:else if column.startsWith('x_')}<CustomFieldCell tables={fieldTables} table={table.name} {column} {row} />
          {/if}
        {/snippet}
      </DataTable>
      <RecordSheet bind:open={sheetOpen} {table} hasFields={fields.length > 0} onsaved={() => reload++} />
    {/key}
  {/if}
</PageShell>
