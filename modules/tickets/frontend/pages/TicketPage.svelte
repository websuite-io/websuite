<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import Hint from '#core/design/Hint.svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { formatNumber } from '#core/design/numbers.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, Building2, Merge, Pencil, Split, Trash2 } from '@lucide/svelte';
  import History from '../components/History.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import SlaDot from '../components/SlaDot.svelte';
  import { slaLines, type SlaOverview } from '../lib/sla';
  import TicketSheet from '../components/TicketSheet.svelte';
  import MergeDialog from '../components/MergeDialog.svelte';
  import SplitDialog from '../components/SplitDialog.svelte';
  import {
    deleteTicket,
    loadAttachments,
    loadRouting,
    loadSla,
    loadTeam,
    loadTicket,
    resolveTicket,
    routingFor,
    updateTicket,
    type RoutingOverview,
    type TicketAttachment
  } from '../lib/api';
  import { PRIORITIES, STATUSES, memberName, priorityLabelKey, statusLabelKey } from '../lib/status';
  import type { TeamMember, Ticket, TicketEvent } from '../types';

  /** Ein Ticket: Beschreibung und Verlauf links, Status, Priorität und Zuteilung rechts. */

  let id = $derived(page.params.id ?? '');
  let ticket = $state<Ticket | null>(null);
  let events = $state<TicketEvent[]>([]);
  let attachments = $state<TicketAttachment[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  let editing = $state(false);
  let sla = $state<SlaOverview | null>(null);
  let routingAll = $state<RoutingOverview | null>(null);
  let merging = $state(false);
  let splitting = $state(false);
  /** Zählt jedes Laden - der Baustein „Änderungen“ lädt dann neu. */
  let loads = $state(0);
  /** Namen der Felder und Anzeige der Werte für „Änderungen“ (Core 1.3.8). */
  let historyLabels = $derived({
    title: t('tickets.field.title'),
    description: t('tickets.field.description'),
    status: t('tickets.field.status'),
    priority: t('tickets.field.priority'),
    assigned_to_id: t('tickets.field.assignedTo'),
    organization_id: t('tickets.field.organization'),
    contact_id: t('tickets.field.contact'),
    category: t('tickets.field.category'),
    queue: t('tickets.field.queue')
  });
  function historyValue(field: string, value: string): string {
    if (field === 'status') return t(statusLabelKey(value));
    if (field === 'priority') return t(priorityLabelKey(value));
    if (field === 'category') return categoryNames[value] ?? value;
    return value;
  }
  /** Kategorien und Warteschlangen des Unternehmens dieses Tickets (Ticket 0.6). */
  let routing = $derived(routingFor(routingAll, ticket?.company_id));
  let categoryNames = $derived(Object.fromEntries(routing.categories.map((c) => [c.key, c.label])));

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
    sla = await loadSla().catch(() => null);
    routingAll = await loadRouting().catch(() => null);
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(ticketId: string) {
    loading = true;
    const result = await loadTicket(ticketId).catch((e) => {
      toast.error(t('tickets.notLoaded', { error: (e as Error).message }));
      return null;
    });
    if (!result) {
      // Zusammengeführt (Ticket 0.6): die alte Kennung führt zum Ziel.
      const target = await resolveTicket(ticketId);
      if (target && target !== ticketId) {
        goto(`/tickets/ticket/${target}`, { replaceState: true });
        return;
      }
    }
    loading = false;
    loads += 1;
    ticket = result?.ticket ?? null;
    events = result?.events ?? [];
    await refreshAttachments(ticketId);
  }

  async function refreshAttachments(ticketId = id) {
    attachments = await loadAttachments(ticketId).catch(() => []);
  }

  /** Ändern und neu laden - der Verlauf schreibt sich am Server. */
  async function change(patch: Partial<Ticket>) {
    try {
      await updateTicket(id, patch);
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove() {
    if (!ticket) return;
    const ok = await confirmAction({
      title: t('tickets.delete.title'),
      description: t('tickets.delete.description', { number: formatNumber(ticket.display_id), title: ticket.title }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    await deleteTicket(id);
    toast.success(t('tickets.deleted'));
    goto('/tickets');
  }

  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<PageShell>
  {#if loading && !ticket}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !ticket}
    <p class="text-muted-foreground">{t('tickets.notFound')} <a href="/tickets">{t('tickets.toList')}</a></p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <a href="/tickets" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{t('tickets.title')}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">{ticket.title}</h1>
          <div class="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <StatusBadge status={ticket.status} />
            {#if ticket.organization_id}
              <a href="/crm/organisation/{ticket.organization_id}" class="inline-flex items-center gap-1 hover:underline">
                <Building2 size={14} />{ticket.organization_name}
              </a>
            {/if}
            <RecordNumber value={ticket.display_id} />
          </div>
        </div>
        <div class="flex flex-wrap gap-2">
          {#if ticket.status === 'done'}
            <Button variant="outline" onclick={() => change({ status: 'open' })}>{t('tickets.reopen')}</Button>
          {:else}
            <Button onclick={() => change({ status: 'done' })}>{t('tickets.close')}</Button>
          {/if}
          <Hint text={t('tickets.split.action')}>
            <Button variant="ghost" size="icon" onclick={() => (splitting = true)} aria-label={t('tickets.split.action')}><Split size={16} /></Button>
          </Hint>
          <Hint text={t('tickets.merge.action')}>
            <Button variant="ghost" size="icon" onclick={() => (merging = true)} aria-label={t('tickets.merge.action')}><Merge size={16} /></Button>
          </Hint>
          <!-- Verlauf je Feld (Core 1.3.8): wer Status, Zuteilung oder Text geändert hat. -->
          <ChangeHistory table="tickets_tickets" {id} name={ticket.title} labels={historyLabels} format={historyValue} version={loads} />
          <Hint text={t('tickets.edit')}>
            <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('tickets.edit')}><Pencil size={16} /></Button>
          </Hint>
          <Hint text={t('common.delete')}>
            <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
          </Hint>
        </div>
      </div>

      <div class="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          {#if ticket.description}<p class="whitespace-pre-line text-sm">{ticket.description}</p>{/if}
          <h2 class="text-sm font-medium">{t('tickets.history.title')}</h2>
          <History
            ticketId={ticket.id}
            {events}
            {team}
            {attachments}
            categories={categoryNames}
            oncomment={(event) => (events = [...events, event])}
            onattachments={() => refreshAttachments()}
          />
        </div>

        <div class="h-fit space-y-6">
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <div class="space-y-1.5">
            <Label for="ticket-status">{t('tickets.field.status')}</Label>
            <select id="ticket-status" class={selectClass} value={ticket.status} onchange={(e) => change({ status: e.currentTarget.value })}>
              {#each STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5">
            <Label for="ticket-priority">{t('tickets.field.priority')}</Label>
            <select id="ticket-priority" class={selectClass} value={ticket.priority} onchange={(e) => change({ priority: e.currentTarget.value })}>
              {#each PRIORITIES as p (p.value)}<option value={p.value}>{t(p.labelKey)}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5">
            <Label for="ticket-assigned">{t('tickets.field.assignedTo')}</Label>
            <select
              id="ticket-assigned"
              class={selectClass}
              value={ticket.assigned_to_id != null ? String(ticket.assigned_to_id) : ''}
              onchange={(e) => change({ assigned_to_id: e.currentTarget.value ? Number(e.currentTarget.value) : null })}
            >
              <option value="">{t('tickets.nobody')}</option>
              {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{memberName(member)}</option>{/each}
            </select>
          </div>
          {#if routing.categories.length || ticket.category}
            <div class="space-y-1.5">
              <Label for="ticket-category">{t('tickets.field.category')}</Label>
              <select id="ticket-category" class={selectClass} value={ticket.category ?? ''} onchange={(e) => change({ category: e.currentTarget.value })}>
                <option value="">{t('tickets.none')}</option>
                {#each routing.categories as c (c.key)}<option value={c.key}>{c.label}</option>{/each}
                {#if ticket.category && !categoryNames[ticket.category]}<option value={ticket.category}>{ticket.category}</option>{/if}
              </select>
            </div>
          {/if}
          {#if routing.queues.length || ticket.queue}
            <div class="space-y-1.5">
              <Label for="ticket-queue" class="inline-flex items-center gap-1.5">{t('tickets.field.queue')}<InfoHint text={t('tickets.field.queueHint')} /></Label>
              <select id="ticket-queue" class={selectClass} value={ticket.queue ?? ''} onchange={(e) => change({ queue: e.currentTarget.value })}>
                <option value="">{t('tickets.none')}</option>
                {#each routing.queues as q (q)}<option value={q}>{q}</option>{/each}
                {#if ticket.queue && !routing.queues.includes(ticket.queue)}<option value={ticket.queue}>{ticket.queue}</option>{/if}
              </select>
            </div>
          {/if}
          <!-- Platz für andere Module, etwa das Projekt des Tickets - ohne sie bleibt er leer. -->
          <Contributions name="tickets.ticket" props={{ ticketId: ticket.id, organizationId: ticket.organization_id }} />
          <SlaDot lines={slaLines(ticket, sla)} showText />
          <div class="space-y-1 text-xs text-muted-foreground">
            <div>{t('tickets.field.created')}: {new Date(ticket.created_at).toLocaleString(language.locale)}</div>
            <div>{t('tickets.field.updated')}: {new Date(ticket.updated_at).toLocaleString(language.locale)}</div>
          </div>
        </div>
        <!-- Zusatzfelder (Core 1.3.4): „Weitere Angaben“ - ohne Felder erscheint nichts. -->
        <CustomFields table="tickets_tickets" row={ticket} onedit={() => (editing = true)} />
        <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
        <Backlinks table="tickets_tickets" id={ticket.id} />
        </div>
      </div>
    </div>
  {/if}
</PageShell>

{#if ticket}
  <MergeDialog bind:open={merging} {ticket} onmerged={(target) => goto(`/tickets/ticket/${target}`)} />
  <SplitDialog bind:open={splitting} {ticket} {events} onsplit={(target) => goto(`/tickets/ticket/${target}`)} />
  <TicketSheet bind:open={editing} title={t('tickets.edit')} {team} values={ticket} onsave={change} />
{/if}
