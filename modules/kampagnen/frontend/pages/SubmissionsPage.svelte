<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadAttributionPage } from '../lib/api';
  import { canAnalyze } from '../lib/rights';
  import NoRight from '../components/NoRight.svelte';
  import type { Attribution } from '../types';

  /**
   * Jede Einsendung eines Formulars mit ihrer Kampagne - wer schrieb und aus welcher Organisation,
   * ein Klick führt ins CRM zu ihr (seit CRM 0.7 hängt die Herkunft an der Organisation). Gefiltert
   * wird am Server, nach Quelle, Medium, Kampagne, Formular und Datum.
   */

  onMount(() => void requireUser());

  let config = $derived<TableConfig>({
    filters: [
      { kind: 'text', key: 'quelle', label: t('kampagnen.field.source'), column: 'utm_source' },
      { kind: 'text', key: 'medium', label: t('kampagnen.field.medium'), column: 'utm_medium' },
      { kind: 'text', key: 'kampagne', label: t('kampagnen.field.campaign'), column: 'utm_campaign' },
      { kind: 'text', key: 'formular', label: t('kampagnen.field.form'), column: 'form_name' },
      { kind: 'boolean', key: 'neu', label: t('kampagnen.field.newContact'), column: 'new_lead' },
      { kind: 'date', key: 'datum', label: t('kampagnen.field.date'), column: 'created_at' }
    ],
    sortable: ['created_at', 'utm_source', 'utm_campaign', 'form_name'],
    defaultSort: { column: 'created_at', ascending: false },
    pageSize: 50
  });

  let columns = $derived([
    { id: 'date', label: t('kampagnen.field.date'), sort: 'created_at', class: 'text-muted-foreground' },
    { id: 'contact', label: t('kampagnen.field.contact'), class: 'font-medium' },
    { id: 'source', label: t('kampagnen.field.source'), sort: 'utm_source' },
    { id: 'medium', label: t('kampagnen.field.medium') },
    { id: 'campaign', label: t('kampagnen.field.campaign'), sort: 'utm_campaign' },
    { id: 'content', label: t('kampagnen.field.content') },
    { id: 'form', label: t('kampagnen.field.form'), sort: 'form_name' }
  ]);

  const load = (state: TableState) => loadAttributionPage(state, config);

  const person = (row: Attribution) =>
    [row.contact_first_name, row.contact_last_name].filter(Boolean).join(' ') || row.organization_name;
</script>

<PageShell>
  {#if !$canAnalyze}
    <div class="space-y-8">
      <h1 class="text-2xl font-bold tracking-tight">{t('kampagnen.submissions.title')}</h1>
      <NoRight />
    </div>
  {:else}
    <DataTable
      title={t('kampagnen.submissions.title')}
      {config}
      {columns}
      {load}
      key={(row: Attribution) => row.id}
      storageKey="kampagnen.leads"
      defaultHidden={['content']}
      searchPlaceholder={t('kampagnen.submissions.search')}
      onrowclick={(row: Attribution) => goto(`/crm/organisation/${row.organization_id}`)}
    >
      {#snippet cell(row: Attribution, column: string)}
        {#if column === 'date'}{new Date(row.created_at).toLocaleString(language.locale)}
        {:else if column === 'contact'}
          {person(row)}
          {#if row.organization_name && person(row) !== row.organization_name}<span class="text-muted-foreground"> · {row.organization_name}</span>{/if}
          {#if !row.new_lead}<Badge variant="outline" class="ml-1 h-5 px-1.5 text-[0.65rem]">{t('kampagnen.again')}</Badge>{/if}
        {:else if column === 'source'}{row.utm_source || '–'}
        {:else if column === 'medium'}{row.utm_medium || '–'}
        {:else if column === 'campaign'}{row.utm_campaign || '–'}
        {:else if column === 'content'}{row.utm_content || '–'}
        {:else if column === 'form'}{row.form_name || '–'}
        {/if}
      {/snippet}
    </DataTable>
  {/if}
</PageShell>
