<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { formatNumber } from '#core/design/numbers.ts';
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
  import { toast } from 'svelte-sonner';
  import ProgressBar from '../components/ProgressBar.svelte';
  import ProjectSheet from '../components/ProjectSheet.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import { applyTemplate, createProject, loadProjectPage, loadTaskStates, loadTeam } from '../lib/api';
  import { STATUSES, memberName, overdue, progressByProject } from '../lib/status';
  import type { Progress, Project, TeamMember } from '../types';

  /** Alle Projekte - dieselbe Datentabelle wie im CRM, gefiltert am Server; Fortschritt je Seite nachgeladen. */

  let team = $state<Map<number, TeamMember>>(new Map());
  let creating = $state(false);
  let progress = $state<Map<string, Progress>>(new Map());
  /** Die Zusatzfelder (Core 1.3.4) - als Spalten, Filter und Sortierung. */
  let customTables = $state<CustomFieldTable[]>([]);
  let customFields = $derived(customTables.find((entry) => entry.name === 'projekte_projects')?.fields ?? []);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    customTables = await loadCustomFieldTables().catch(() => []);
  });

  let config = $derived<TableConfig>(withCustomFields<TableConfig>({
    filters: [
      { kind: 'choice', key: 'status', label: t('projekte.field.status'), column: 'status', options: STATUSES.map((s) => ({ value: s.value, label: t(s.labelKey) })) },
      {
        kind: 'select',
        key: 'verantwortlich',
        label: t('projekte.field.owner'),
        column: 'owner_id',
        nullValue: 'niemand',
        options: [{ value: 'niemand', label: t('projekte.nobody') }, ...[...team.values()].map((m) => ({ value: String(m.id), label: memberName(m) }))]
      },
      { kind: 'date', key: 'faellig', label: t('projekte.field.due'), column: 'due_date' }
    ],
    sortable: ['display_id', 'name', 'status', 'due_date', 'updated_at'],
    defaultSort: { column: 'updated_at', ascending: false },
    pageSize: 50
  }, customFields, language.locale, { yes: t('customFields.yes'), no: t('customFields.no') }));

  let columns = $derived([
    { id: 'name', label: t('projekte.field.name'), sort: 'name', class: 'font-medium' },
    { id: 'organization', label: t('projekte.field.organization') },
    // Die Nummer dezent hinter der Organisation, mit Strichen (`O3305-PR1`, `RecordNumber`).
    { id: 'number', label: t('projekte.field.number'), sort: 'display_id', class: 'whitespace-nowrap text-xs' },
    { id: 'status', label: t('projekte.field.status'), sort: 'status' },
    { id: 'progress', label: t('projekte.field.progress') },
    { id: 'owner', label: t('projekte.field.owner') },
    { id: 'due', label: t('projekte.field.due'), sort: 'due_date' },
    { id: 'updated', label: t('projekte.field.updated'), sort: 'updated_at' },
    // Zusatzfelder - die Spalte heißt wie das Feld (`x_…`) und sortiert danach.
    ...customFieldColumns(customFields, language.locale)
  ]);

  async function load(state: TableState) {
    const page = await loadProjectPage(state, config);
    progress = progressByProject(await loadTaskStates(page.rows.map((p) => p.id)).catch(() => []));
    return page;
  }

  async function save(values: Partial<Project>, templateId?: string) {
    const project = await createProject(values);
    if (templateId) await applyTemplate(project.id, templateId).catch((e) => toast.error((e as Error).message));
    toast.success(t('projekte.created', { number: formatNumber(project.display_id) }));
    goto(`/projekte/projekt/${project.id}`);
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
</script>

<PageShell>
  <DataTable
    title={t('projekte.title')}
    {config}
    {columns}
    {load}
    key={(project: Project) => project.id}
    storageKey="projekte"
    defaultHidden={['updated', ...hiddenCustomColumns(customFields)]}
    searchPlaceholder={t('projekte.search')}
    onrowclick={(project: Project) => goto(`/projekte/projekt/${project.id}`)}
  >
    {#snippet actions()}
      <Button data-onboarding="projekte.neu" onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('projekte.create')}</Button>
    {/snippet}
    {#snippet cell(project: Project, column: string)}
      {#if column === 'number'}<RecordNumber value={project.display_id} copy={false} />
      {:else if column === 'name'}{project.name}
      {:else if column === 'organization'}
        {#if project.organization_id}
          <a href="/crm/organisation/{project.organization_id}" class="hover:underline" onclick={(e) => e.stopPropagation()}>{project.organization_name}</a>
        {:else}–{/if}
      {:else if column === 'status'}<StatusBadge status={project.status} />
      {:else if column === 'progress'}<ProgressBar progress={progress.get(project.id)} />
      {:else if column === 'owner'}{project.owner_id != null ? memberName(team.get(project.owner_id)) : '–'}
      {:else if column === 'due'}
        <span class={overdue(project.due_date, project.status) ? 'font-medium text-destructive' : ''}>{date(project.due_date)}</span>
      {:else if column === 'updated'}{new Date(project.updated_at).toLocaleDateString(language.locale)}
      {:else if column.startsWith('x_')}<CustomFieldCell tables={customTables} table="projekte_projects" {column} row={project} />
      {/if}
    {/snippet}
  </DataTable>
</PageShell>

<ProjectSheet bind:open={creating} title={t('projekte.create')} {team} onsave={save} />
