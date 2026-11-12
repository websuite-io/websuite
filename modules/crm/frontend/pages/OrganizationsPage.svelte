<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableState } from '#core/design/data-table/dataTable.ts';
  import { Button } from '#design/ui/button/index.ts';
  import * as DropdownMenu from '#design/ui/dropdown-menu/index.ts';
  import { listFieldValue } from '#core/shell/registry.ts';
  import CustomFieldCell from '#core/design/custom-fields/CustomFieldCell.svelte';
  import {
    customFieldColumns,
    hiddenCustomColumns,
    loadCustomFieldTables,
    type CustomFieldTable
  } from '#core/api/customFields.ts';
  import { toast } from 'svelte-sonner';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { Building2, ChevronDown, FileUp, PencilLine, Plus, Trash2, UserPlus } from '@lucide/svelte';
  import Hint from '#design/Hint.svelte';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import BulkEditSheet from '../components/BulkEditSheet.svelte';
  import { checkDuplicates } from '../lib/cleanData';
  import { db } from '#core/api/db.ts';
  import StatusBadge from '../components/StatusBadge.svelte';
  import PhoneLink from '../components/PhoneLink.svelte';
  import PersonLeadSheet from '../components/PersonLeadSheet.svelte';
  import RecordSheet from '../components/RecordSheet.svelte';
  import { create, loadPage, loadTeam, updateMany } from '../lib/api';
  import { personName } from '../lib/chronicle';
  import { ORGANIZATION_FIELDS, payload } from '../lib/forms';
  import { expandStatusAlias, SAVED_VIEWS, savedViewOf } from '../lib/organizationQuery';
  import { extraOrganizationFields, organizationTableConfig } from '../lib/organizationTable';
  import { contactPhone } from '../lib/phone';
  import { LEAD_STATUSES } from '../lib/status';
  import type { Organization, TeamMember } from '../types';
  import { companies } from '#core/shell/companies.svelte.ts';
  import { loadCustomerFile, type CustomerFile } from '../lib/companyStates';

  /**
   * Die Hauptansicht des CRM (seit CRM 0.7): alle Organisationen mit ihrem Status - die eine
   * Liste statt Leads und Organisationen. „Leads“ und „Kunden“ in der Seitenleiste sind
   * gespeicherte Filter dieser Liste (`?status=offen`, `?status=kunde`). Gefiltert und geblättert
   * wird am Server, in der Datentabelle des Core. Dazu, was nur hier gilt: Anlegen, die
   * Massenänderung von Status und Zuständigkeit und der Platz `crm.leads.actions` - dort startet
   * „Anrufe“ (`crm.anrufe`) genau diese Liste, mit Filter.
   *
   * Mehrere Unternehmen (CRM 0.8): der Status ist der des Unternehmens, in dem man arbeitet - unter
   * „Alle“ bei gemeinsamer Kundenkartei der des Haupt-Unternehmens (die Spalte sagt es). Bei
   * getrennter Kartei fragt das Anlegen unter „Alle“ nach dem Unternehmen.
   */

  let team = $state<Map<number, TeamMember>>(new Map());
  let creatingOrganization = $state(false);
  let creatingPerson = $state(false);
  /** Die Zusatzfelder (Core 1.3.4) - als Spalten, Filter und Sortierung. */
  let customTables = $state<CustomFieldTable[]>([]);
  let customFields = $derived(customTables.find((entry) => entry.name === 'crm_organizations')?.fields ?? []);
  let config = $derived(organizationTableConfig(team, customFields));

  // `?status=offen` (Seitenleiste „Leads“) ausschreiben, bevor die Tabelle die Adresse liest.
  let expanded = $derived(expandStatusAlias(page.url.searchParams));
  $effect(() => {
    if (expanded !== null) void goto(`/crm?${expanded}`, { replaceState: true });
  });

  let view = $derived(savedViewOf(page.url.searchParams));
  let title = $derived(t(SAVED_VIEWS.find((v) => v.id === view)?.labelKey ?? 'crm.organizations.title'));

  let customerFile = $state<CustomerFile>('shared');
  $effect(() => companies.ensure());
  let statusLabel = $derived(
    companies.all && customerFile === 'shared' && companies.home
      ? t('crm.states.statusFor', { company: companies.byId(companies.home)?.name ?? '' })
      : t('crm.field.status')
  );

  let extraFields = $derived(extraOrganizationFields());
  let columns = $derived([
    { id: 'name', label: t('crm.field.name'), sort: 'name' },
    { id: 'status', label: statusLabel, sort: 'status' },
    { id: 'contact', label: t('crm.field.contactPerson') },
    { id: 'phone', label: t('crm.field.phone') },
    { id: 'city', label: t('crm.field.city'), sort: 'city' },
    { id: 'assigned', label: t('crm.leads.column.assigned') },
    { id: 'contacted', label: t('crm.leads.lastContacted'), sort: 'last_contacted_at' },
    { id: 'updated', label: t('crm.leads.column.updated'), sort: 'updated_at' },
    { id: 'source', label: t('crm.field.source') },
    { id: 'industry', label: t('crm.field.industry') },
    // Spalten anderer Module (`listFields` unter `crm.organizations`).
    ...extraFields.map((field) => ({ id: `x:${field.key}`, label: t(field.label) })),
    // Zusatzfelder - die Spalte heißt wie das Feld (`x_…`) und sortiert danach.
    ...customFieldColumns(customFields, language.locale)
  ]);

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    customTables = await loadCustomFieldTables().catch(() => []);
    customerFile = await loadCustomerFile();
  });

  const load = (state: TableState) => loadPage<Organization>('crm_organizations', state, config);

  let bulkEditing = $state(false);
  let bulkIds = $state<string[]>([]);
  let bulkDone = $state<() => Promise<void>>(async () => {});

  function openBulkEdit(ids: string[], done: () => Promise<void>) {
    bulkIds = ids;
    bulkDone = done;
    bulkEditing = true;
  }

  async function bulkDelete(ids: string[], done: () => Promise<void>) {
    const ok = await confirmAction({
      title: t('crm.bulk.delete.title', { count: ids.length }),
      description: t('crm.bulk.delete.description', { count: ids.length }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    const { error } = await db.from('crm_organizations').delete().in('id', ids);
    if (error) {
      toast.error(t('crm.common.notChanged', { error: error.message }));
      return;
    }
    toast.success(t('crm.bulk.deleted', { count: ids.length }));
    await done();
  }

  /** Was die Datei beim Export trägt - die Spalten der Liste, lesbar benannt (Core 1.3.8). */
  let exportColumns = $derived([
    { column: 'display_id', label: t('crm.export.number') },
    { column: 'name', label: t('crm.field.name') },
    { column: 'status', label: t('crm.field.status') },
    { column: 'kind', label: t('crm.field.kind') },
    { column: 'industry', label: t('crm.field.industry') },
    { column: 'street', label: t('crm.field.street') },
    { column: 'postal_code', label: t('crm.field.postalCode') },
    { column: 'city', label: t('crm.field.city') },
    { column: 'country', label: t('crm.field.country') },
    { column: 'website', label: t('crm.field.website') },
    { column: 'email', label: t('crm.field.email') },
    { column: 'phone_country', label: t('crm.field.phoneCountry') },
    { column: 'phone_area', label: t('crm.field.phoneArea') },
    { column: 'phone_number', label: t('crm.field.phoneNumber') },
    { column: 'source', label: t('crm.field.source') },
    { column: 'assigned_to_username', label: t('crm.field.assignedTo') },
    { column: 'contact_first_name', label: t('crm.export.contactFirstName') },
    { column: 'contact_last_name', label: t('crm.export.contactLastName') },
    { column: 'contact_email', label: t('crm.export.contactEmail') },
    { column: 'last_contacted_at', label: t('crm.leads.lastContacted') },
    { column: 'created_at', label: t('crm.export.createdAt') },
    ...customFields.map((f) => ({ column: f.name, label: language.locale.startsWith('en') && f.label_en ? f.label_en : f.label_de }))
  ]);

  let bulkStatus = $state('');
  let bulkAssign = $state('');

  async function bulkChange(ids: string[], patch: Record<string, unknown>, what: string, done: () => Promise<void>) {
    try {
      await updateMany('crm_organizations', ids, patch);
      toast.success(t('crm.organizations.bulk.done', { count: ids.length, what }));
      await done();
    } catch (e) {
      toast.error(t('crm.common.notChanged', { error: (e as Error).message }));
    }
  }

  /** Vor dem Anlegen (CRM 0.8): gibt es sie schon? Dann erst nachfragen. */
  async function saveOrganization(values: Record<string, unknown>) {
    const hits = await checkDuplicates({
      name: values.name, website: values.website, email: values.email,
      phone_country: values.phone_country, phone_area: values.phone_area, phone_number: values.phone_number
    }).catch(() => []);
    if (hits.length) {
      const ok = await confirmAction({
        title: t('crm.duplicates.beforeCreate.title'),
        description: t('crm.duplicates.beforeCreate.description', {
          names: hits.slice(0, 3).map((h) => `${h.name} (${formatNumber(h.display_id)})`).join(', ')
        }),
        confirmLabel: t('crm.duplicates.beforeCreate.anyway')
      });
      if (!ok) throw new Error(t('crm.duplicates.beforeCreate.cancelled'));
    }
    const company = typeof values.company_id === 'string' && values.company_id ? { company_id: values.company_id } : {};
    const org = await create<Organization>('crm_organizations', { ...payload(ORGANIZATION_FIELDS, values), ...company });
    goto(`/crm/organisation/${org.id}`);
  }

  function contactName(org: Organization) {
    return [org.contact_first_name, org.contact_last_name].filter(Boolean).join(' ');
  }

  function date(iso: string | null) {
    return iso ? new Date(iso).toLocaleDateString(language.locale) : '–';
  }
</script>

<PageShell>
  {#if expanded === null}
    <DataTable
      {title}
      {config}
      {columns}
      {load}
      key={(org: Organization) => org.id}
      storageKey="crm-organizations-list"
      defaultHidden={['updated', 'source', 'industry', ...hiddenCustomColumns(customFields)]}
      searchPlaceholder={t('crm.leads.search')}
      exportTable="crm_organizations"
      {exportColumns}
      exportName="crm-organisationen"
      selectable
      onrowclick={(org: Organization) => goto(`/crm/organisation/${org.id}`)}
    >
      {#snippet actions()}
        <DropdownMenu.Root>
          <DropdownMenu.Trigger>
            {#snippet child({ props })}
              <Button variant="outline" data-onboarding="crm.neu" {...props}><Plus size={16} class="mr-1" />{t('crm.organizations.new')}<ChevronDown size={14} class="ml-1" /></Button>
            {/snippet}
          </DropdownMenu.Trigger>
          <DropdownMenu.Content align="end" class="w-56">
            <DropdownMenu.Item onclick={() => (creatingOrganization = true)}>
              <Building2 size={14} class="mr-2 text-muted-foreground" />{t('crm.organizations.create')}
            </DropdownMenu.Item>
            <DropdownMenu.Item onclick={() => (creatingPerson = true)}>
              <UserPlus size={14} class="mr-2 text-muted-foreground" />{t('crm.organizations.createPerson')}
            </DropdownMenu.Item>
            <DropdownMenu.Separator />
            <DropdownMenu.Item onclick={() => goto('/crm/import')}>
              <FileUp size={14} class="mr-2 text-muted-foreground" />{t('crm.import.fromFile')}
            </DropdownMenu.Item>
          </DropdownMenu.Content>
        </DropdownMenu.Root>
        <!-- Platz für Erweiterungen, etwa „Anrufe starten“ mit genau dieser Liste (`crm.anrufe`). -->
        <Contributions name="crm.leads.actions" props={{ search: page.url.search }} />
      {/snippet}
      {#snippet bulk(ids: string[], done: () => Promise<void>)}
        <select
          class="h-8 rounded-md border border-input bg-background px-2 text-sm"
          bind:value={bulkStatus}
          aria-label={t('crm.leads.bulk.setStatus')}
          onchange={() => {
            if (bulkStatus) void bulkChange(ids, { status: bulkStatus }, t('crm.leads.bulk.statusSet'), done);
            bulkStatus = '';
          }}
        >
          <option value="">{t('crm.leads.bulk.setStatus')}</option>
          {#each LEAD_STATUSES as status (status.value)}<option value={status.value}>{t(status.labelKey)}</option>{/each}
        </select>
        <select
          class="h-8 rounded-md border border-input bg-background px-2 text-sm"
          bind:value={bulkAssign}
          aria-label={t('crm.leads.bulk.assignTo')}
          onchange={() => {
            if (bulkAssign) void bulkChange(ids, { assigned_to_id: bulkAssign === 'none' ? null : bulkAssign }, t('crm.leads.bulk.assigned'), done);
            bulkAssign = '';
          }}
        >
          <option value="">{t('crm.leads.bulk.assignTo')}</option>
          <option value="none">{t('crm.leads.bulk.nobody')}</option>
          {#each [...team.values()] as member (member.id)}
            <option value={String(member.id)}>{personName(member, t)}</option>
          {/each}
        </select>
        <!-- Weitere Felder und Zusatzfelder, Löschen (CRM 0.8). -->
        <Hint text={t('crm.bulk.more')}>
          <Button size="icon-sm" variant="ghost" onclick={() => openBulkEdit(ids, done)} aria-label={t('crm.bulk.more')}><PencilLine /></Button>
        </Hint>
        <Hint text={t('crm.bulk.delete.title', { count: ids.length })}>
          <Button size="icon-sm" variant="ghost" class="text-destructive" onclick={() => bulkDelete(ids, done)} aria-label={t('crm.bulk.delete.title', { count: ids.length })}><Trash2 /></Button>
        </Hint>
      {/snippet}
      {#snippet cell(org: Organization, column: string)}
        {#if column === 'name'}
          <a href="/crm/organisation/{org.id}" class="font-medium hover:underline" onclick={(e) => e.stopPropagation()}>{org.name}</a>
          <div class="text-xs"><RecordNumber value={org.display_id} copy={false} /></div>
        {:else if column === 'status'}
          <StatusBadge status={org.status} />
        {:else if column === 'contact'}
          {contactName(org) || '–'}
          {#if org.contact_role || org.contact_email}
            <div class="text-xs text-muted-foreground">
              {#if org.contact_email}
                <a href="mailto:{org.contact_email}" class="text-primary hover:underline" onclick={(e) => e.stopPropagation()}>{org.contact_email}</a>
              {:else}{org.contact_role}{/if}
            </div>
          {/if}
        {:else if column === 'phone'}
          <!-- Die Nummer des Ansprechpartners, sonst die der Organisation. -->
          <PhoneLink phone={contactPhone(org)} />
        {:else if column === 'city'}
          {[org.postal_code, org.city].filter(Boolean).join(' ') || '–'}
        {:else if column === 'assigned'}
          {org.assigned_to_id != null ? personName(team.get(org.assigned_to_id), t) : '–'}
        {:else if column === 'contacted'}
          {date(org.last_contacted_at)}
        {:else if column === 'updated'}
          {date(org.updated_at)}
        {:else if column === 'source'}
          {org.source || '–'}
        {:else if column === 'industry'}
          {org.industry || '–'}
        {:else if column.startsWith('x_')}
          <CustomFieldCell tables={customTables} table="crm_organizations" {column} row={org} />
        {:else if column.startsWith('x:')}
          {@const field = extraFields.find((f) => `x:${f.key}` === column)}
          {@const value = field ? listFieldValue(org as unknown as Record<string, unknown>, field.column) : ''}
          <!-- Feste Werte (`options`) mit ihrem Namen, etwa „Registriert“ statt `registered`. -->
          {@const option = field?.options?.find((o) => o.value === value)}
          {(option ? t(option.label) : value) || '–'}
        {/if}
      {/snippet}
    </DataTable>
  {/if}
</PageShell>

<RecordSheet
  bind:open={creatingOrganization}
  title={t('crm.organizations.create')}
  fields={ORGANIZATION_FIELDS}
  values={{}}
  onsave={saveOrganization}
  custom="crm_organizations"
  company={customerFile === 'separate'}
/>
<BulkEditSheet
  bind:open={bulkEditing}
  count={bulkIds.length}
  {customFields}
  onapply={(patch, label) => bulkChange(bulkIds, patch, label, bulkDone)}
/>
<PersonLeadSheet bind:open={creatingPerson} {team} withCompany={customerFile === 'separate'} />
