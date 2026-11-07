<script lang="ts">
  import { BRAND } from '#core/design/brand/brand.ts';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableState } from '#core/design/data-table/dataTable.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import NocoDBFields from './NocoDBFields.svelte';
  import { loadExternalPage, loadExternalTable, loadRecordLeads } from './data';
  import { externalTableConfig, HIDDEN } from './externalTable';
  import type { ExternalLink, ExternalRecord, ExternalTable } from './data';

  /**
   * Eine gespiegelte NocoDB-Tabelle (Sales, Projekte, Server …) in derselben
   * Datentabelle wie Leads und Organisationen: Spalten von NocoDB, Filter aus
   * ihren Typen, gefiltert am Server. Ein Klick zeigt die Zeile ganz und die
   * Personen, an denen sie hängt. Nur lesen.
   */

  let name = $derived(decodeURIComponent(page.params.table ?? ''));
  let table = $state<ExternalTable | null>(null);
  let loaded = $state(false);
  let open = $state(false);
  let selected = $state<ExternalRecord | null>(null);
  let selectedLeads = $state<ExternalLink[]>([]);

  onMount(() => void requireUser());

  $effect(() => {
    const current = name;
    loaded = false;
    void loadExternalTable(current)
      .catch(() => null)
      .then((result) => {
        if (current !== name) return;
        table = result;
        loaded = true;
      });
  });

  let config = $derived(externalTableConfig(table?.columns ?? []));
  let columns = $derived(
    (table?.columns ?? [])
      .filter((c) => !['CreatedAt', 'UpdatedAt'].includes(c.title))
      .map((c) => ({ id: c.title, label: c.title, sort: `data.${c.title}`, class: 'max-w-64 truncate' }))
  );

  const load = (state: TableState) => loadExternalPage(name, state, config);

  async function show(record: ExternalRecord) {
    selected = record;
    selectedLeads = [];
    open = true;
    selectedLeads = await loadRecordLeads(record.id).catch(() => []);
  }

  function cellText(value: unknown) {
    return value === undefined || value === null || value === '' ? '–' : String(value);
  }
</script>

<svelte:head>
  <title>{name} · CRM - {BRAND.name}</title>
</svelte:head>

<PageShell>
  {#if !loaded}
    <Skeleton class="h-40 w-full" />
  {:else if !table}
    <p class="rounded-lg border border-dashed bg-card p-8 text-center text-sm text-muted-foreground">{t('crm.nocodb.tableMissing')}</p>
  {:else}
    {#key table.id}
      <DataTable
        title={table.label || name}
        hint={t('crm.nocodb.tableHint')}
        {config}
        {columns}
        {load}
        key={(record: ExternalRecord) => record.id}
        storageKey={`crm-nocodb-${table.external_id || name}`}
        defaultHidden={columns.filter((c) => HIDDEN.has(c.id)).map((c) => c.id)}
        onrowclick={show}
      >
        {#snippet cell(record: ExternalRecord, column: string)}{cellText(record.data[column])}{/snippet}
      </DataTable>
    {/key}
  {/if}
</PageShell>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full space-y-4 overflow-y-auto sm:max-w-lg">
    {#if selected}
      <Sheet.Header>
        <Sheet.Title>{selected.title}</Sheet.Title>
      </Sheet.Header>
      <div class="space-y-4 px-4 pb-4">
        <NocoDBFields values={selected.data} order={(table?.columns ?? []).map((c) => c.title)} />
        <div class="space-y-1.5">
          <h3 class="text-sm font-medium">{t('crm.nocodb.people', { count: selectedLeads.length })}</h3>
          {#if selectedLeads.length}
            <ul class="space-y-1 text-sm">
              {#each selectedLeads as link (link.id)}
                <li>
                  <a href="/crm/organisation/{link.organization_id}" class="font-medium hover:underline">
                    {[link.contact_first_name, link.contact_last_name].filter(Boolean).join(' ') || link.organization_name}
                    <span class="font-normal text-muted-foreground">· {link.organization_name}</span>
                  </a>
                </li>
              {/each}
            </ul>
          {:else}
            <p class="text-sm text-muted-foreground">{t('crm.nocodb.noPeople')}</p>
          {/if}
        </div>
      </div>
    {/if}
  </Sheet.Content>
</Sheet.Root>
