<!--
  Die Tickets eines Projekts in der Seitenleiste „Verbindungen“ (Platz `projekte.project.links`): offene zuerst,
  je Zeile Status als Punkt, Titel als Link und die Nummer; mehr als fünf klappen hinter „Alle … zeigen“.
  Ohne Tickets erscheint nichts.
-->
<script lang="ts">
  import { Ticket } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { LinkSection, taskStatus } from '#modules/projekte/public/index.ts';
  import { loadProjectTickets, type TicketLink } from './links';

  let { projectId }: { projectId: string } = $props();

  const FIRST = 5;
  let tickets = $state<TicketLink[]>([]);
  let all = $state(false);

  $effect(() => {
    const id = projectId;
    all = false;
    loadProjectTickets(id)
      .then((rows) => {
        if (id === projectId) tickets = rows.sort((a, b) => Number(a.ticket_status === 'done') - Number(b.ticket_status === 'done'));
      })
      .catch(() => (tickets = []));
  });

  let shown = $derived(all ? tickets : tickets.slice(0, FIRST));
</script>

{#if tickets.length}
  <LinkSection title={t('projekte.tickets', { count: tickets.length })} icon={Ticket}>
    <ul class="space-y-1 text-sm">
      {#each shown as link (link.id)}
        {@const label = t(`projekte.ticketStatus.${link.ticket_status}`)}
        <li class="flex min-w-0 items-center gap-2">
          <Hint text={label}>
            <span class="size-2 shrink-0 rounded-full {taskStatus(link.ticket_status).dot}" role="img" aria-label={label}></span>
          </Hint>
          <a href="/tickets/ticket/{link.ticket_id}" class="min-w-0 flex-1 truncate hover:underline {link.ticket_status === 'done' ? 'text-muted-foreground' : ''}">{link.ticket_title}</a>
          <RecordNumber value={link.ticket_number} copy={false} class="shrink-0 text-xs" />
        </li>
      {/each}
    </ul>
    {#if tickets.length > FIRST}
      <Button variant="ghost" size="xs" onclick={() => (all = !all)}>
        {all ? t('projekte.tickets.fewer') : t('projekte.tickets.all', { count: tickets.length })}
      </Button>
    {/if}
  </LinkSection>
{/if}
