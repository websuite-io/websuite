<!--
  Beitrag zum Formular eines neuen Tickets (Platz `tickets.ticket.project`): das Projekt aus den
  laufenden Projekten der Organisation. Vorgabe ist „Support“ (leer) - das Projekt, in das ein
  Ticket ohne Wahl kommt; gibt es es noch nicht, legt der Server es an. Die Wahl geht nach
  `values.project_id`; das Formular speichert sie, und die Nummer des Tickets beginnt mit dem Projekt.
-->
<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadOrganizationProjects, type ProjectChoice } from './links';

  let { organizationId, values }: { organizationId: string; values: { project_id: string } } = $props();

  let projects = $state<ProjectChoice[]>([]);

  $effect(() => {
    const id = organizationId;
    if (!id) return;
    loadOrganizationProjects(id)
      .then((rows) => {
        if (id === organizationId) projects = rows;
      })
      .catch(() => (projects = []));
  });

  const support = $derived(projects.find((p) => p.support));
  const running = $derived(projects.filter((p) => !p.support && p.status !== 'done' && p.status !== 'cancelled'));
</script>

<div class="space-y-1.5">
  <Label for="ticket-new-project" class="flex items-center gap-1">{t('projekte.ticket.project')}<InfoHint text={t('projekte.tickets.projectHint')} /></Label>
  <select
    id="ticket-new-project"
    class="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
    value={values.project_id}
    onchange={(event) => (values.project_id = event.currentTarget.value)}
  >
    <!-- Die Kennung hinten, klein geht in einer Auswahl nicht. -->
    <option value="">{support ? `${t('projekte.tickets.support')} · ${formatNumber(support.display_id)}` : t('projekte.tickets.supportNew')}</option>
    {#each running as project (project.id)}<option value={project.id}>{project.name} · {formatNumber(project.display_id)}</option>{/each}
  </select>
</div>
