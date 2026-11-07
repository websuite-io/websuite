<script lang="ts">
  import { formatNumber } from '#core/design/numbers.ts';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { goto } from '$app/navigation';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Plus } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { applyTemplate, createProject, loadOrganizationProjects, loadTaskStates, loadTeam } from '../lib/api';
  import { OPEN_STATUSES, progressByProject } from '../lib/status';
  import ProgressBar from './ProgressBar.svelte';
  import ProjectSheet from './ProjectSheet.svelte';
  import StatusBadge from './StatusBadge.svelte';
  import type { Progress, Project, TeamMember } from '../types';

  /**
   * Die Projekte einer Organisation - ein Beitrag zur Seite der Organisation im CRM
   * (`contributions['crm.organization']` in `module.ts`). Das CRM reicht `organizationId` herein.
   */
  let { organizationId }: { organizationId: string } = $props();

  let projects = $state<Project[]>([]);
  let progress = $state<Map<string, Progress>>(new Map());
  let team = $state<Map<number, TeamMember>>(new Map());
  let creating = $state(false);
  let showClosed = $state(false);

  $effect(() => {
    const id = organizationId;
    loadOrganizationProjects(id)
      .then(async (rows) => {
        projects = rows;
        progress = progressByProject(await loadTaskStates(rows.map((p) => p.id)).catch(() => []));
      })
      .catch(() => (projects = []));
  });
  $effect(() => {
    loadTeam()
      .then((m) => (team = m))
      .catch(() => {});
  });

  let open = $derived(projects.filter((p) => OPEN_STATUSES.includes(p.status)));
  let closed = $derived(projects.filter((p) => !OPEN_STATUSES.includes(p.status)));
  let shown = $derived(showClosed ? projects : open);

  async function save(values: Partial<Project>, templateId?: string) {
    const project = await createProject({ ...values, organization_id: organizationId });
    if (templateId) await applyTemplate(project.id, templateId).catch((e) => toast.error((e as Error).message));
    toast.success(t('projekte.created', { number: formatNumber(project.display_id) }));
    goto(`/projekte/projekt/${project.id}`);
  }
</script>

<section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center justify-between gap-2">
    <h2 class="text-sm font-medium">{t('projekte.org.title', { count: open.length })}</h2>
    <Hint text={t('projekte.create')}>
      <Button size="icon-sm" variant="ghost" onclick={() => (creating = true)} aria-label={t('projekte.create')}><Plus /></Button>
    </Hint>
  </div>
  {#if shown.length === 0}
    <p class="text-sm text-muted-foreground">{t('projekte.org.none')}</p>
  {:else}
    <ul class="divide-y text-sm">
      {#each shown as project (project.id)}
        <li class="flex items-center justify-between gap-2 py-2">
          <div class="flex min-w-0 items-baseline gap-2">
            <a href="/projekte/projekt/{project.id}" class="min-w-0 truncate font-medium hover:underline">{project.name}</a>
            <RecordNumber value={project.display_id} class="text-xs" />
          </div>
          <div class="flex shrink-0 items-center gap-3">
            <ProgressBar progress={progress.get(project.id)} />
            <StatusBadge status={project.status} />
          </div>
        </li>
      {/each}
    </ul>
  {/if}
  {#if closed.length}
    <Button size="sm" variant="link" class="h-auto px-0" onclick={() => (showClosed = !showClosed)}>
      {showClosed ? t('projekte.org.hideClosed') : t('projekte.org.showClosed', { count: closed.length })}
    </Button>
  {/if}
</section>

<ProjectSheet bind:open={creating} title={t('projekte.create')} {team} fixedOrganization onsave={save} />
