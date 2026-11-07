<script lang="ts">
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, Building2, CalendarRange, CopyPlus, Flag, Kanban, List, Pencil, Trash2 } from '@lucide/svelte';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import TaskBoard from '../components/TaskBoard.svelte';
  import TaskSheet from '../components/TaskSheet.svelte';
  import ProgressBar from '../components/ProgressBar.svelte';
  import ProjectSheet from '../components/ProjectSheet.svelte';
  import StatusBadge from '../components/StatusBadge.svelte';
  import TaskList from '../components/TaskList.svelte';
  import MilestoneList from '../components/MilestoneList.svelte';
  import ProjectConnections from '../components/ProjectConnections.svelte';
  import { deleteProject, loadProject, loadTeam, saveAsTemplate, updateProject } from '../lib/api';
  import Contributions from '#core/shell/Contributions.svelte';
  import { modules } from '#core/shell/registry.svelte.ts';
  import CustomFields from '#core/design/custom-fields/CustomFields.svelte';
  import Backlinks from '#core/design/custom-fields/Backlinks.svelte';
  import { STATUSES, memberName, overdue, progressByProject, statusLabelKey } from '../lib/status';
  import type { Milestone, Project, Task, TeamMember } from '../types';

  /**
   * Ein Projekt: in der Mitte die Meilensteine (aufklappen zeigt Status und Aufgaben zum Abhaken), umschaltbar
   * auf Liste, Board und Zeitplan; rechts (am Handy darunter) „Verbindungen“ - Kunde, Ordner, Tickets,
   * Bausteine … aus dem Platz `projekte.project.links` -, dann Status, Verantwortung und Termine.
   */

  let id = $derived(page.params.id ?? '');
  let project = $state<Project | null>(null);
  let milestones = $state<Milestone[]>([]);
  let tasks = $state<Task[]>([]);
  let team = $state<Map<number, TeamMember>>(new Map());
  let loading = $state(true);
  let editing = $state(false);
  /**
   * Meilensteine (Standard), Liste, Board (Projekt 0.8) oder Zeitplan (Platz `projekte.project.timeline`,
   * `projekte.gantt`) - gemerkt je Browser. Der Schlüssel ist neu (`projekte.ansicht`), damit alle mit den
   * Meilensteinen beginnen.
   */
  type View = 'milestones' | 'list' | 'board' | 'timeline';
  const VIEW_KEY = 'projekte.ansicht';
  let view = $state<View>(readView());
  /** Den Zeitplan gibt es nur, solange eine Erweiterung ihn beiträgt - aus heißt aus. */
  let hasTimeline = $derived(modules.contributions('projekte.project.timeline').length > 0);
  let shownView = $derived<View>(view === 'timeline' && !hasTimeline ? 'milestones' : view);
  let openTask = $state<Task | null>(null);
  let taskOpen = $state(false);
  let loads = $state(0);

  function readView(): View {
    try {
      const stored = localStorage.getItem(VIEW_KEY);
      return stored === 'list' || stored === 'board' || stored === 'timeline' ? stored : 'milestones';
    } catch {
      return 'milestones';
    }
  }

  function setView(value: View) {
    view = value;
    try {
      localStorage.setItem(VIEW_KEY, value);
    } catch {
      /* ohne Speicher bleibt die Wahl nur für diese Seite */
    }
  }

  function showTask(task: Task) {
    openTask = task;
    taskOpen = true;
  }

  /** `?aufgabe=<id>` (aus der Glocke, der Suche, „Meine Aufgaben“) öffnet die Aufgabe. */
  $effect(() => {
    const wanted = page.url.searchParams.get('aufgabe');
    if (!wanted || !tasks.length || taskOpen) return;
    const found = tasks.find((x) => x.id === wanted);
    if (found) showTask(found);
  });

  async function asTemplate() {
    if (!project) return;
    try {
      const template = await saveAsTemplate(project.id, project.name);
      toast.success(t('projekte.templates.saved', { name: template.name }));
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  onMount(async () => {
    if (!(await requireUser())) return;
    team = await loadTeam().catch(() => new Map());
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(projectId: string) {
    const result = await loadProject(projectId).catch((e) => {
      toast.error(t('projekte.notLoaded', { error: (e as Error).message }));
      return null;
    });
    loading = false;
    project = result?.project ?? null;
    milestones = result?.milestones ?? [];
    tasks = result?.tasks ?? [];
    loads += 1;
    if (openTask) openTask = tasks.find((x) => x.id === openTask!.id) ?? null;
  }

  async function change(patch: Partial<Project>) {
    try {
      await updateProject(id, patch);
      await load(id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function remove() {
    if (!project) return;
    const ok = await confirmAction({
      title: t('projekte.delete.title'),
      description: t('projekte.delete.description', { name: project.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    await deleteProject(id);
    toast.success(t('projekte.deleted'));
    goto('/projekte');
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '–');
  let viewOptions = $derived([
    { value: 'milestones' as const, label: t('projekte.view.milestones'), icon: Flag },
    { value: 'list' as const, label: t('projekte.view.list'), icon: List },
    { value: 'board' as const, label: t('projekte.view.board'), icon: Kanban },
    ...(hasTimeline ? [{ value: 'timeline' as const, label: t('projekte.view.timeline'), icon: CalendarRange }] : [])
  ]);
  let historyLabels = $derived({
    name: t('projekte.field.name'),
    description: t('projekte.field.description'),
    status: t('projekte.field.status'),
    owner: t('projekte.field.owner'),
    organization: t('projekte.field.organization'),
    start_date: t('projekte.field.start'),
    due_date: t('projekte.field.due'),
    portal_visible: t('projekte.field.portal')
  });
  const historyValue = (field: string, value: string) => (field === 'status' ? t(statusLabelKey(value)) : value);
  let progress = $derived(progressByProject(tasks).get(id));
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<PageShell>
  {#if loading && !project}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !project}
    <p class="text-muted-foreground">{t('projekte.notFound')} <a href="/projekte">{t('projekte.toList')}</a></p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <a href="/projekte" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{t('projekte.title')}
          </a>
          <h1 class="text-2xl font-bold tracking-tight">{project.name}</h1>
          <div class="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
            <StatusBadge status={project.status} />
            {#if project.organization_id}
              <a href="/crm/organisation/{project.organization_id}" class="inline-flex items-center gap-1 hover:underline">
                <Building2 size={14} />{project.organization_name}
              </a>
            {/if}
            <RecordNumber value={project.display_id} />
            <ProgressBar {progress} />
          </div>
        </div>
        <div class="flex flex-wrap gap-2">
          {#if project.status === 'done' || project.status === 'cancelled'}
            <Button variant="outline" onclick={() => change({ status: 'active' })}>{t('projekte.reopen')}</Button>
          {:else}
            <Button onclick={() => change({ status: 'done' })}>{t('projekte.close')}</Button>
          {/if}
          <ChangeHistory table="projekte_projects" {id} name={project.name} labels={historyLabels} format={historyValue} version={loads} />
          <Hint text={t('projekte.templates.fromProject')}>
            <Button variant="ghost" size="icon" onclick={asTemplate} aria-label={t('projekte.templates.fromProject')}><CopyPlus size={16} /></Button>
          </Hint>
          <Hint text={t('projekte.edit')}>
            <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('projekte.edit')}><Pencil size={16} /></Button>
          </Hint>
          <Hint text={t('common.delete')}>
            <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
          </Hint>
        </div>
      </div>

      <div class="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div class="min-w-0 space-y-4">
          {#if project.description}<p class="whitespace-pre-line text-sm">{project.description}</p>{/if}
          <div class="flex flex-wrap items-center justify-between gap-2">
            <h2 class="text-lg font-semibold tracking-tight">{t(shownView === 'milestones' ? 'projekte.milestones' : 'projekte.tasks')}</h2>
            <ToggleGroup label={t('projekte.view.label')} value={shownView} onchange={setView} options={viewOptions} />
          </div>
          {#if shownView === 'milestones'}
            <MilestoneList projectId={project.id} {tasks} {milestones} {team} onopen={showTask} onchange={() => load(id)} />
          {:else}
            <div class="rounded-lg border bg-card p-4 sm:p-5">
              {#if shownView === 'timeline'}
                <!-- Der Zeitplan einer Erweiterung (`projekte.gantt`): Balken aus Beginn und Frist. -->
                <Contributions
                  name="projekte.project.timeline"
                  props={{ tasks, milestones, onopen: showTask, onchange: () => load(id) }}
                />
              {:else if shownView === 'board'}
                <TaskBoard projectId={project.id} {tasks} {team} onopen={showTask} onchange={() => load(id)} />
              {:else}
                <TaskList projectId={project.id} {tasks} {milestones} {team} onopen={showTask} onchange={() => load(id)} />
              {/if}
            </div>
          {/if}
        </div>
        <aside class="h-fit space-y-6">
        <!-- Was zum Projekt gehört: Kunde, Ordner und die Abschnitte der Erweiterungen (`projekte.project.links`). -->
        <ProjectConnections {project} onchange={() => load(id)} />
        <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <div class="space-y-1.5">
            <Label for="project-status">{t('projekte.field.status')}</Label>
            <select id="project-status" class={selectClass} value={project.status} onchange={(e) => change({ status: e.currentTarget.value })}>
              {#each STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
            </select>
          </div>
          <div class="space-y-1.5">
            <Label for="project-owner">{t('projekte.field.owner')}</Label>
            <select
              id="project-owner"
              class={selectClass}
              value={project.owner_id != null ? String(project.owner_id) : ''}
              onchange={(e) => change({ owner_id: e.currentTarget.value ? Number(e.currentTarget.value) : null })}
            >
              <option value="">{t('projekte.nobody')}</option>
              {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{memberName(member)}</option>{/each}
            </select>
          </div>
          <div class="flex items-center justify-between gap-2">
            <Label for="project-portal" class="flex items-center gap-1">{t('projekte.field.portal')}<InfoHint text={t('projekte.field.portalHint')} /></Label>
            <Switch id="project-portal" checked={project.portal_visible} onCheckedChange={(value) => change({ portal_visible: value })} />
          </div>
          <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
            <dt class="text-muted-foreground">{t('projekte.field.start')}</dt><dd>{date(project.start_date)}</dd>
            <dt class="text-muted-foreground">{t('projekte.field.due')}</dt>
            <dd class={overdue(project.due_date, project.status) ? 'font-medium text-destructive' : ''}>{date(project.due_date)}</dd>
          </dl>
          <div class="space-y-1 text-xs text-muted-foreground">
            <div>{t('projekte.field.created')}: {new Date(project.created_at).toLocaleString(language.locale)}</div>
            <div>{t('projekte.field.updated')}: {new Date(project.updated_at).toLocaleString(language.locale)}</div>
          </div>
        </div>
        <!-- Zusatzfelder (Core 1.3.4): „Weitere Angaben“ - ohne Felder erscheint nichts. -->
        <CustomFields table="projekte_projects" row={project} onedit={() => (editing = true)} />
        <!-- Wer über ein Verweis-Zusatzfeld hierher zeigt - ohne Verweise erscheint nichts. -->
        <Backlinks table="projekte_projects" id={project.id} />
        </aside>
      </div>
    </div>
  {/if}
</PageShell>

{#if project}
  <TaskSheet bind:open={taskOpen} task={openTask} {milestones} {team} projectInPortal={project.portal_visible} onchange={() => load(id)} />
  <ProjectSheet bind:open={editing} title={t('projekte.edit')} {team} values={project} onsave={change} />
{/if}
