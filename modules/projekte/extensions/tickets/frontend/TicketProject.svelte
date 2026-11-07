<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { linkTicket, loadOrganizationProjects, loadTicketLink, unlinkTicket, type ProjectChoice } from './links';

  /**
   * Beitrag zur Ticket-Seite (Platz `tickets.ticket`): zu welchem Projekt das Ticket gehört - eines
   * der Projekte seiner Organisation. Die Tickets wissen nichts davon; die Zuordnung hält die Erweiterung
   * `projekte.tickets`. Ein Ticket mit Projekt behält eines (Nummern Stufe 3): „kein Projekt“ gibt es
   * nur, solange es keines hat. Die Nummer bleibt beim Umhängen.
   */
  let { ticketId, organizationId }: { ticketId: string; organizationId: string | null } = $props();

  let projects = $state<ProjectChoice[]>([]);
  let current = $state('');

  $effect(() => {
    const ticket = ticketId;
    const org = organizationId;
    (org ? loadOrganizationProjects(org) : Promise.resolve([]))
      .then((rows) => (projects = rows))
      .catch(() => (projects = []));
    loadTicketLink(ticket)
      .then((link) => (current = link?.project_id ?? ''))
      .catch(() => (current = ''));
  });

  async function choose(projectId: string) {
    try {
      if (projectId) await linkTicket(projectId, ticketId);
      else await unlinkTicket(ticketId);
      current = projectId;
      toast.success(t(projectId ? 'projekte.ticket.linked' : 'projekte.ticket.unlinked'));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
</script>

{#if projects.length || current}
  <div class="space-y-1.5">
    <Label for="ticket-project">{t('projekte.ticket.project')}</Label>
    <select
      id="ticket-project"
      class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
      value={current}
      onchange={(e) => choose(e.currentTarget.value)}
    >
      {#if !current}<option value="">{t('projekte.ticket.none')}</option>{/if}
      {#each projects as project (project.id)}<option value={project.id}>{project.name} · {formatNumber(project.display_id)}</option>{/each}
    </select>
  </div>
{/if}
