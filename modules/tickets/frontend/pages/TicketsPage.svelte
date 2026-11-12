<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#design/PageShell.svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { formatNumber } from '#core/design/numbers.ts';
  import Contributions from '#core/shell/Contributions.svelte';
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
  import { Bell, Plus } from '@lucide/svelte';
  import Hint from '#design/Hint.svelte';
  import NotifyDialog from '../components/NotifyDialog.svelte';
  import { toast } from 'svelte-sonner';
  import StatusBadge from '../components/StatusBadge.svelte';
  import SlaDot from '../components/SlaDot.svelte';
  import { slaAnywhere, slaLines, type SlaOverview } from '../lib/sla';
  import TicketSheet from '../components/TicketSheet.svelte';
  import { createTicket, loadOrganizationName, loadRouting, loadSla, loadTeam, loadTicketPage, updateTickets, type RoutingOverview } from '../lib/api';
  import { ORGANIZATION_PARAM, organizationFilter } from '../lib/views';
  import { PRIORITIES, STATUSES, memberName, priorityLabelKey } from '../lib/status';
  import type { TeamMember, Ticket } from '../types';

  /** Alle Tickets - dieselbe Datentabelle wie im CRM, gefiltert am Server. */

  let team = $state<Map<number, TeamMember>>(new Map());
  let creating = $state(false);
  let notifying = $state(false);
  /** Kategorien und Warteschlangen aller sichtbaren Unternehmen (Ticket 0.6) - für Filter und Spalten. */
  let routing = $state<RoutingOverview | null>(null);
  let allRouting = $derived(routing ? [routing, ...Object.values(routing.companies ?? {})] : []);
  let categoryNames = $derived(Object.fromEntries(allRouting.flatMap((r) => r.categories.map((c) => [c.key, c.label]))));
  let queues = $derived([...new Set(allRouting.flatMap((r) => r.queues))].sort());
  let sla = $state<SlaOverview | null>(null);
  /** Die Zusatzfelder (Core 1.3.4) - als Spalten, Filter und Sortierung. */
  let customTables = $state<CustomFieldTable[]>([]);
  let customFields = $derived(customTables.find((entry) => entry.name === 'tickets_tickets')?.fields ?? []);
  /**
   * Filter „Organisation“ (`?organisation=…`, Link der Karte im CRM): als Chip über der Liste, mit dem
   * Namen der Organisation, sobald er geladen ist.
   */
  let organizationId = $derived(page.url.searchParams.get(ORGANIZATION_PARAM) ?? '');
  let organization = $state<{ id: string; name: string } | null>(null);
  $effect(() => {
    const id = organizationId;
    if (!id || organization?.id === id) return;
    loadOrganizationName(id)
      .then((found) => {
        if (id === organizationId) organization = found;
      })
      .catch(() => {});
  });
  /** Die Ampel rechnet mit der Uhr - jede Minute neu. */
  let now = $state(new Date());

  onMount(() => {
    void (async () => {
      if (!(await requireUser())) return;
      team = await loadTeam().catch(() => new Map());
      sla = await loadSla().catch(() => null);
      routing = await loadRouting().catch(() => null);
      customTables = await loadCustomFieldTables().catch(() => []);
    })();
    const timer = setInterval(() => (now = new Date()), 60_000);
    return () => clearInterval(timer);
  });

  let config = $derived<TableConfig>(withCustomFields<TableConfig>({
    filters: [
      { kind: 'choice', key: 'status', label: t('tickets.field.status'), column: 'status', options: STATUSES.map((s) => ({ value: s.value, label: t(s.labelKey) })) },
      { kind: 'choice', key: 'prioritaet', label: t('tickets.field.priority'), column: 'priority', options: PRIORITIES.map((p) => ({ value: p.value, label: t(p.labelKey) })) },
      {
        kind: 'select',
        key: 'zugeteilt',
        label: t('tickets.field.assignedTo'),
        column: 'assigned_to_id',
        nullValue: 'niemand',
        options: [{ value: 'niemand', label: t('tickets.nobody') }, ...[...team.values()].map((m) => ({ value: String(m.id), label: memberName(m) }))]
      },
      ...(queues.length
        ? [{ kind: 'choice' as const, key: 'warteschlange', label: t('tickets.field.queue'), column: 'queue', options: queues.map((q) => ({ value: q, label: q })) }]
        : []),
      ...(Object.keys(categoryNames).length
        ? [{ kind: 'choice' as const, key: 'kategorie', label: t('tickets.field.category'), column: 'category', options: Object.entries(categoryNames).map(([value, label]) => ({ value, label })) }]
        : []),
      { kind: 'date', key: 'angelegt', label: t('tickets.field.created'), column: 'created_at' },
      organizationFilter(t('tickets.field.organization'), organization)
    ],
    sortable: ['number', 'title', 'status', 'priority', 'updated_at', 'created_at', 'queue', 'category'],
    defaultSort: { column: 'updated_at', ascending: false },
    pageSize: 50
  }, customFields, language.locale, { yes: t('customFields.yes'), no: t('customFields.no') }));

  let columns = $derived([
    { id: 'title', label: t('tickets.field.title'), sort: 'title', class: 'font-medium' },
    { id: 'organization', label: t('tickets.field.organization') },
    // Die Nummer dezent hinter der Organisation, mit Strichen (`O3305-PR1-T1`, `RecordNumber`).
    { id: 'number', label: t('tickets.field.number'), sort: 'number', class: 'whitespace-nowrap text-xs' },
    ...(slaAnywhere(sla) ? [{ id: 'sla', label: t('tickets.sla.column') }] : []),
    { id: 'status', label: t('tickets.field.status'), sort: 'status' },
    { id: 'priority', label: t('tickets.field.priority'), sort: 'priority' },
    { id: 'assigned', label: t('tickets.field.assignedTo') },
    ...(queues.length ? [{ id: 'queue', label: t('tickets.field.queue'), sort: 'queue' }] : []),
    ...(Object.keys(categoryNames).length ? [{ id: 'category', label: t('tickets.field.category'), sort: 'category' }] : []),
    { id: 'updated', label: t('tickets.field.updated'), sort: 'updated_at' },
    { id: 'created', label: t('tickets.field.created'), sort: 'created_at' },
    // Zusatzfelder - die Spalte heißt wie das Feld (`x_…`) und sortiert danach.
    ...customFieldColumns(customFields, language.locale)
  ]);

  const load = (state: TableState) => loadTicketPage(state, config);

  /**
   * Massenänderung (Ticket 0.7): ein Feld für alle ausgewählten Tickets - über `/api/db` in einem Rutsch,
   * mit denselben Prüfungen wie einzeln (Zuständig nur aus dem Team, Kategorie und Warteschlange des
   * Unternehmens). Passt es für eines nicht, ändert sich keines.
   */
  let bulkValues = $state({ status: '', priority: '', assigned: '', category: '', queue: '' });

  async function bulkChange(ids: string[], patch: Partial<Ticket>, done: () => Promise<void>) {
    try {
      await updateTickets(ids, patch);
      toast.success(t('tickets.bulk.done', { count: ids.length }));
      await done();
    } catch (e) {
      toast.error(t('tickets.bulk.failed', { error: (e as Error).message }));
    }
  }

  function pick(field: keyof typeof bulkValues, ids: string[], done: () => Promise<void>, patch: (value: string) => Partial<Ticket>) {
    const value = bulkValues[field];
    bulkValues[field] = '';
    if (value) void bulkChange(ids, patch(value), done);
  }

  const bulkClass = 'h-8 max-w-40 rounded-md border border-input bg-background px-2 text-sm';

  async function save(values: Partial<Ticket>) {
    const ticket = await createTicket(values);
    toast.success(t('tickets.created', { number: formatNumber(ticket.display_id) }));
    goto(`/tickets/ticket/${ticket.id}`);
  }
</script>

<PageShell>
  <DataTable
    title={t('tickets.title')}
    {config}
    {columns}
    {load}
    key={(ticket: Ticket) => ticket.id}
    storageKey="tickets"
    defaultHidden={['created', ...hiddenCustomColumns(customFields)]}
    searchPlaceholder={t('tickets.search')}
    selectable
    onrowclick={(ticket: Ticket) => goto(`/tickets/ticket/${ticket.id}`)}
  >
    {#snippet actions()}
      <!-- Platz für Erweiterungen, etwa „Im Helpdesk öffnen“ - ohne sie bleibt er leer. -->
      <Contributions name="tickets.list.actions" />
      <Hint text={t('tickets.notify.title')}>
        <Button variant="ghost" size="icon" aria-label={t('tickets.notify.title')} onclick={() => (notifying = true)}><Bell size={16} /></Button>
      </Hint>
      <Button data-onboarding="tickets.neu" onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('tickets.create')}</Button>
    {/snippet}
    {#snippet bulk(ids: string[], done: () => Promise<void>)}
      <Button size="sm" variant="outline" onclick={() => bulkChange(ids, { status: 'done' }, done)}>{t('tickets.bulk.close')}</Button>
      <select class={bulkClass} bind:value={bulkValues.status} aria-label={t('tickets.bulk.status')} onchange={() => pick('status', ids, done, (v) => ({ status: v }))}>
        <option value="">{t('tickets.bulk.status')}</option>
        {#each STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
      </select>
      <select class={bulkClass} bind:value={bulkValues.priority} aria-label={t('tickets.bulk.priority')} onchange={() => pick('priority', ids, done, (v) => ({ priority: v }))}>
        <option value="">{t('tickets.bulk.priority')}</option>
        {#each PRIORITIES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
      </select>
      <select class={bulkClass} bind:value={bulkValues.assigned} aria-label={t('tickets.bulk.assign')} onchange={() => pick('assigned', ids, done, (v) => ({ assigned_to_id: v === 'none' ? null : Number(v) }))}>
        <option value="">{t('tickets.bulk.assign')}</option>
        <option value="none">{t('tickets.nobody')}</option>
        {#each [...team.values()] as m (m.id)}<option value={String(m.id)}>{memberName(m)}</option>{/each}
      </select>
      {#if Object.keys(categoryNames).length}
        <select class={bulkClass} bind:value={bulkValues.category} aria-label={t('tickets.bulk.category')} onchange={() => pick('category', ids, done, (v) => ({ category: v === 'none' ? '' : v }))}>
          <option value="">{t('tickets.bulk.category')}</option>
          <option value="none">{t('tickets.none')}</option>
          {#each Object.entries(categoryNames) as [key, label] (key)}<option value={key}>{label}</option>{/each}
        </select>
      {/if}
      {#if queues.length}
        <select class={bulkClass} bind:value={bulkValues.queue} aria-label={t('tickets.bulk.queue')} onchange={() => pick('queue', ids, done, (v) => ({ queue: v === 'none' ? '' : v }))}>
          <option value="">{t('tickets.bulk.queue')}</option>
          <option value="none">{t('tickets.none')}</option>
          {#each queues as q (q)}<option value={q}>{q}</option>{/each}
        </select>
      {/if}
    {/snippet}
    {#snippet cell(ticket: Ticket, column: string)}
      {#if column === 'number'}<RecordNumber value={ticket.display_id} copy={false} />
      {:else if column === 'title'}{ticket.title}
      {:else if column === 'organization'}
        {#if ticket.organization_id}
          <a href="/crm/organisation/{ticket.organization_id}" class="hover:underline" onclick={(e) => e.stopPropagation()}>{ticket.organization_name}</a>
        {:else}–{/if}
      {:else if column === 'sla'}<SlaDot lines={slaLines(ticket, sla, now)} />
      {:else if column === 'status'}<StatusBadge status={ticket.status} />
      {:else if column === 'priority'}{t(priorityLabelKey(ticket.priority))}
      {:else if column === 'assigned'}{ticket.assigned_to_id != null ? memberName(team.get(ticket.assigned_to_id)) : '–'}
      {:else if column === 'queue'}{ticket.queue || '–'}
      {:else if column === 'category'}{ticket.category ? (categoryNames[ticket.category] ?? ticket.category) : '–'}
      {:else if column === 'updated'}{new Date(ticket.updated_at).toLocaleDateString(language.locale)}
      {:else if column === 'created'}{new Date(ticket.created_at).toLocaleDateString(language.locale)}
      {:else if column.startsWith('x_')}<CustomFieldCell tables={customTables} table="tickets_tickets" {column} row={ticket} />
      {/if}
    {/snippet}
  </DataTable>
</PageShell>

<NotifyDialog bind:open={notifying} />
<TicketSheet bind:open={creating} title={t('tickets.create')} {team} onsave={save} />
