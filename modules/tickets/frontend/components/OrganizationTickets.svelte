<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { goto } from '$app/navigation';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Card, CardContent, CardHeader, CardTitle } from '#core/design/ui/card/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { createTicket, loadOrganizationTickets, loadTeam, ORGANIZATION_TICKETS } from '../lib/api';
  import { memberName } from '../lib/status';
  import { organizationHref } from '../lib/views';
  import StatusBadge from './StatusBadge.svelte';
  import TicketSheet from './TicketSheet.svelte';
  import type { TeamMember, Ticket } from '../types';

  /**
   * Die Tickets einer Organisation - ein Beitrag zur Seite der Organisation im CRM
   * (`contributions['crm.organization']` in `module.ts`). Das CRM reicht `organizationId` herein.
   */
  let { organizationId }: { organizationId: string } = $props();

  // Offene und erledigte getrennt, je höchstens `ORGANIZATION_TICKETS` mit der Zahl aller (Ticket 1.0).
  let open = $state<Ticket[]>([]);
  let openTotal = $state(0);
  let done = $state<Ticket[]>([]);
  let doneTotal = $state(0);
  let team = $state<Map<number, TeamMember>>(new Map());
  let creating = $state(false);
  let showDone = $state(false);

  $effect(() => {
    const id = organizationId;
    loadOrganizationTickets(id)
      .then((page) => ((open = page.rows), (openTotal = page.total)))
      .catch(() => ((open = []), (openTotal = 0)));
    loadOrganizationTickets(id, true)
      .then((page) => ((done = page.rows), (doneTotal = page.total)))
      .catch(() => ((done = []), (doneTotal = 0)));
  });
  $effect(() => {
    loadTeam()
      .then((m) => (team = m))
      .catch(() => {});
  });

  let shown = $derived(showDone ? [...open, ...done] : open);
  let more = $derived(openTotal > open.length || (showDone && doneTotal > done.length));

  async function save(values: Partial<Ticket>) {
    const ticket = await createTicket({ ...values, organization_id: organizationId });
    toast.success(t('tickets.created', { number: formatNumber(ticket.display_id) }));
    goto(`/tickets/ticket/${ticket.id}`);
  }
</script>

<Card>
  <CardHeader class="flex flex-row items-center justify-between">
    <CardTitle>{t('tickets.org.title', { count: openTotal })}</CardTitle>
    <Hint text={t('tickets.create')}>
      <Button size="icon" variant="ghost" onclick={() => (creating = true)} aria-label={t('tickets.create')}><Plus size={16} /></Button>
    </Hint>
  </CardHeader>
  <CardContent class="space-y-2">
    {#if shown.length === 0}
      <p class="text-sm text-muted-foreground">{t('tickets.org.none')}</p>
    {:else}
      <ul class="divide-y text-sm">
        {#each shown as ticket (ticket.id)}
          <li class="flex items-center justify-between gap-2 py-2">
            <div class="min-w-0">
              <a href="/tickets/ticket/{ticket.id}" class="font-medium hover:underline">{ticket.title}</a>
              <div class="flex flex-wrap gap-x-2 text-xs text-muted-foreground">
                <RecordNumber value={ticket.display_id} />
                {ticket.assigned_to_id != null ? memberName(team.get(ticket.assigned_to_id)) : t('tickets.unassigned')}
              </div>
            </div>
            <StatusBadge status={ticket.status} />
          </li>
        {/each}
      </ul>
    {/if}
    {#if more}
      <!-- Mehr als die neuesten: der Weg zu allen, als Filter-Chip in der Liste der Tickets. -->
      <p class="text-xs"><a href={organizationHref(organizationId)} class="text-primary hover:underline" data-organization-tickets>{t('tickets.org.more', { count: ORGANIZATION_TICKETS })}</a></p>
    {/if}
    {#if doneTotal}
      <Button size="sm" variant="link" class="h-auto px-0" onclick={() => (showDone = !showDone)}>
        {showDone ? t('tickets.org.hideDone') : t('tickets.org.showDone', { count: doneTotal })}
      </Button>
    {/if}
  </CardContent>
</Card>

<TicketSheet bind:open={creating} title={t('tickets.create')} {team} {organizationId} onsave={save} />
