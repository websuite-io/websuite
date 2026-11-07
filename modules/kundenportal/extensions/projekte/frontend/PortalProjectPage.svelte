<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { ArrowLeft, CircleCheck, Circle, Download, File as FileIcon } from '@lucide/svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { safeHref } from '#core/design/safeHref.ts';
  import { formatBytes } from '#core/api/account.ts';
  import { loadProject, projectStatusKey, projectStatusVariant, type PortalProject } from './projects';
  import { StatusBadge } from '#modules/kundenportal/public/index.ts';

  /**
   * Ein Projekt, wie der Kunde es sieht: Stand, Termine, Fortschritt, Meilensteine und die freigegebenen
   * Aufgaben (Projekt 0.8: Titel, Stand, Frist; seit 0.9 die eigens freigegebenen Anhänge). Zurück geht es
   * zu „Leistungen“ - dort stehen die Projekte seit 25.10.2026 (nach Projekten gruppiert).
   */

  let id = $derived(page.params.id ?? '');
  let project = $state<PortalProject | null>(null);
  let loading = $state(true);
  let failed = $state('');

  onMount(() => void requireUser());

  $effect(() => {
    const wanted = id;
    if (!wanted) return;
    loading = true;
    loadProject(wanted)
      .then((result) => (project = result))
      .catch((e) => (failed = (e as Error).message))
      .finally(() => (loading = false));
  });

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
  let share = $derived(project && project.tasks_total ? Math.round((project.tasks_done / project.tasks_total) * 100) : null);
</script>

<PageShell>
  <div class="space-y-8">
    <a href="/kundenportal/leistungen" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
      <ArrowLeft size={14} />{t('kundenportal.project.back')}
    </a>
    {#if loading}
      <Skeleton class="h-40 w-full" />
    {:else if failed || !project}
      <p class="text-sm text-destructive">{failed || t('kundenportal.project.notFound')}</p>
    {:else}
      <div class="space-y-1">
        <h1 class="text-2xl font-bold tracking-tight">{project.name}</h1>
        <!-- Die Nummer klein neben dem Stand, nicht im Titel. -->
        <div class="flex items-center gap-2">
          <Badge variant={projectStatusVariant(project.status)}>{t(projectStatusKey(project.status))}</Badge>
          <RecordNumber value={project.number} class="text-xs" />
        </div>
      </div>

      <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
        {#if share !== null}
          <div class="space-y-1.5">
            <p class="text-sm font-medium">{t('kundenportal.project.progress', { percent: share })}</p>
            <span class="block h-2 overflow-hidden rounded-full bg-muted">
              <span class="block h-full rounded-full bg-primary" style="width: {share}%"></span>
            </span>
          </div>
        {/if}
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt class="text-muted-foreground">{t('kundenportal.project.start')}</dt><dd>{date(project.start_date)}</dd>
          <dt class="text-muted-foreground">{t('kundenportal.project.due')}</dt><dd>{date(project.due_date)}</dd>
        </dl>
        {#if project.description}<p class="whitespace-pre-line text-sm">{project.description}</p>{/if}
      </section>

      {#if project.tickets?.length}
        <section class="space-y-3">
          <h2 class="text-lg font-semibold tracking-tight">{t('kundenportal.project.tickets')}</h2>
          <ul class="divide-y overflow-hidden rounded-lg border bg-card">
            {#each project.tickets as ticket (ticket.id)}
              <li>
                <a href="/kundenportal/ticket/{ticket.id}" class="flex items-center gap-3 p-4 text-sm transition-colors hover:bg-muted/40">
                  <span class="min-w-0 flex-1">
                    <span class="block truncate">{ticket.title}</span>
                    <span class="block text-xs"><RecordNumber value={ticket.number} copy={false} /></span>
                  </span>
                  <StatusBadge status={ticket.status} />
                </a>
              </li>
            {/each}
          </ul>
        </section>
      {/if}

      {#if project.milestones?.length}
        <section class="space-y-3">
          <h2 class="text-lg font-semibold tracking-tight">{t('kundenportal.project.milestones')}</h2>
          <ul class="divide-y rounded-lg border bg-card">
            {#each project.milestones as milestone, index (index)}
              <li class="flex items-center gap-3 p-4 text-sm">
                {#if milestone.done}
                  <CircleCheck size={18} class="shrink-0 text-success" aria-label={t('kundenportal.project.reached')} />
                {:else}
                  <Circle size={18} class="shrink-0 text-muted-foreground" aria-label={t('kundenportal.project.open')} />
                {/if}
                <span class="min-w-0 flex-1 {milestone.done ? 'text-muted-foreground' : 'font-medium'}">{milestone.title}</span>
                {#if milestone.due_date}<span class="text-muted-foreground tabular-nums">{date(milestone.due_date)}</span>{/if}
              </li>
            {/each}
          </ul>
        </section>
      {/if}

      {#if project.tasks?.length}
        <section class="space-y-3">
          <h2 class="text-lg font-semibold tracking-tight">{t('kundenportal.projekte.tasks')}</h2>
          <ul class="divide-y rounded-lg border bg-card">
            {#each project.tasks as task (task.id)}
              <li class="space-y-3 p-4 text-sm">
                <div class="flex items-center gap-3">
                  {#if task.done}
                    <CircleCheck size={18} class="shrink-0 text-success" aria-hidden="true" />
                  {:else}
                    <Circle size={18} class="shrink-0 text-muted-foreground" aria-hidden="true" />
                  {/if}
                  <span class="min-w-0 flex-1 {task.done ? 'text-muted-foreground' : 'font-medium'}">{task.title}</span>
                  <span class="text-xs text-muted-foreground">{t(`kundenportal.projekte.task.${task.status}`)}</span>
                  {#if task.due_date}<span class="text-muted-foreground tabular-nums">{date(task.due_date)}</span>{/if}
                </div>
                {#if task.attachments?.length}
                  <Attachment.Group class="flex flex-wrap gap-2 pl-7">
                    {#each task.attachments as file (file.id)}
                      {@const url = `/api/portal/projects/${project.id}/attachments/${file.id}`}
                      <Attachment.Root size="sm" class="max-w-64">
                        <Attachment.Media variant="icon"><FileIcon /></Attachment.Media>
                        <Attachment.Content class="min-w-0">
                          <Attachment.Title class="truncate">
                            <a href={safeHref(url)} target="_blank" rel="noopener noreferrer" class="hover:underline">{file.name}</a>
                          </Attachment.Title>
                          <Attachment.Description>{formatBytes(file.size)}</Attachment.Description>
                        </Attachment.Content>
                        <Attachment.Actions class="relative z-10">
                          <Hint text={t('kundenportal.projekte.download', { name: file.name })}>
                            <a
                              href={safeHref(`${url}?download=true`)}
                              class="inline-flex size-7 items-center justify-center rounded-md hover:bg-muted"
                              aria-label={t('kundenportal.projekte.download', { name: file.name })}><Download size={14} /></a
                            >
                          </Hint>
                        </Attachment.Actions>
                      </Attachment.Root>
                    {/each}
                  </Attachment.Group>
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/if}
    {/if}
  </div>
</PageShell>
