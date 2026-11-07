<script lang="ts">
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { Trash2 } from '@lucide/svelte';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Textarea } from '#core/design/ui/textarea/index.ts';
  import ChangeHistory from '#core/design/ChangeHistory.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { addComment, deleteComment, deleteTask, loadComments, updateTask } from '../lib/api';
  import { TASK_STATUSES, memberName } from '../lib/status';
  import { taskDateProblem, taskDraft, taskPatch, type TaskDraft } from '../lib/forms';
  import Contributions from '#core/shell/Contributions.svelte';
  import TaskAttachments from './TaskAttachments.svelte';
  import type { Milestone, Task, TaskComment, TeamMember } from '../types';

  /**
   * Eine Aufgabe bearbeiten (Projekt 0.8): Titel, Beschreibung, Status, Zuständiger aus dem Team,
   * Meilenstein, Beginn, Frist, im Portal zeigen - darunter die Kommentare des Teams (nie im Portal)
   * und oben der Verlauf (Core 1.3.8). Gespeichert wird mit „Speichern“, kommentiert sofort. Seit 0.9
   * die Anhänge (`TaskAttachments`); was gespeichert wird, rechnet `lib/forms.ts` (Vitest).
   */
  interface Props {
    open: boolean;
    task: Task | null;
    milestones: Milestone[];
    team: Map<number, TeamMember>;
    /** Das Projekt ist im Portal freigegeben - sonst ist der Schalter für die Aufgabe ohne Wirkung. */
    projectInPortal?: boolean;
    onchange: () => void;
  }

  let { open = $bindable(), task, milestones, team, projectInPortal = false, onchange }: Props = $props();

  let draft = $state<TaskDraft>({ title: '', description: '', status: 'open', assigned: '', milestone: '', start: '', due: '', portal: false });
  let dateProblem = $derived(taskDateProblem(draft));
  let comments = $state<TaskComment[]>([]);
  let comment = $state('');
  let saving = $state(false);
  let version = $state(0);
  let me = $derived(Number(get(currentUser)?.id));
  let staff = $derived(Boolean(get(currentUser)?.is_staff));

  $effect(() => {
    if (open && task) {
      draft = taskDraft(task);
      comment = '';
      void refreshComments(task.id);
    }
  });

  async function refreshComments(id: string) {
    comments = await loadComments(id).catch(() => []);
  }

  async function save(event: SubmitEvent) {
    event.preventDefault();
    const patch = taskPatch(draft);
    if (!task || !patch || dateProblem) return;
    saving = true;
    try {
      await updateTask(task.id, patch);
      toast.success(t('projekte.task.saved'));
      version += 1;
      open = false;
      onchange();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      saving = false;
    }
  }

  async function remove() {
    if (!task) return;
    const ok = await confirmAction({
      title: t('projekte.task.deleteTitle'),
      description: t('projekte.task.deleteDescription', { title: task.title }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    try {
      await deleteTask(task.id);
      toast.success(t('projekte.task.deleted'));
      open = false;
      onchange();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function send() {
    if (!task || !comment.trim()) return;
    try {
      await addComment(task.id, comment.trim());
      comment = '';
      await refreshComments(task.id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  async function removeComment(row: TaskComment) {
    try {
      await deleteComment(row.id);
      await refreshComments(row.task_id);
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const statusLabel = (value: string) => t(TASK_STATUSES.find((s) => s.value === value)?.labelKey ?? value);
  const historyLabels = $derived({
    title: t('projekte.task.field.title'),
    description: t('projekte.field.description'),
    status: t('projekte.task.field.status'),
    assigned_to: t('projekte.task.field.assigned'),
    milestone: t('projekte.task.field.milestone'),
    start_date: t('projekte.field.start'),
    due_date: t('projekte.task.field.due'),
    portal_visible: t('projekte.task.field.portal'),
    done: t('projekte.task.field.done'),
    position: t('projekte.task.field.position')
  });
  const historyValue = (field: string, value: string) => (field === 'status' ? statusLabel(value) : value);
  const selectClass = 'h-9 w-full rounded-md border border-input bg-background px-3 text-sm';
</script>

<Sheet.Root bind:open>
  <Sheet.Content side="right" class="w-full overflow-y-auto sm:max-w-md">
    <Sheet.Header>
      <div class="flex items-center justify-between gap-2 pr-8">
        <Sheet.Title>{t('projekte.task.edit')}</Sheet.Title>
        {#if task}
          <div class="flex items-center gap-1">
            <!-- „Öffnen in …“ von Erweiterungen, etwa Nextcloud Deck (`projekte.deck`). -->
            <Contributions name="projekte.task.open" props={{ task, projectId: task.project_id }} />
            <ChangeHistory table="projekte_tasks" id={task.id} name={task.title} labels={historyLabels} format={historyValue} {version} />
            <Hint text={t('projekte.task.delete')}>
              <Button variant="ghost" size="icon" aria-label={t('projekte.task.delete')} onclick={remove}><Trash2 size={16} /></Button>
            </Hint>
          </div>
        {/if}
      </div>
    </Sheet.Header>
    {#if task}
      <div class="space-y-8 px-4 pb-6">
        <form class="space-y-4" onsubmit={save}>
          <div class="space-y-1.5">
            <Label for="task-title">{t('projekte.task.field.title')}</Label>
            <Input id="task-title" bind:value={draft.title} required />
          </div>
          <div class="grid gap-4 sm:grid-cols-2">
            <div class="space-y-1.5">
              <Label for="task-status">{t('projekte.task.field.status')}</Label>
              <select id="task-status" class={selectClass} bind:value={draft.status}>
                {#each TASK_STATUSES as s (s.value)}<option value={s.value}>{t(s.labelKey)}</option>{/each}
              </select>
            </div>
            <div class="space-y-1.5">
              <Label for="task-assigned">{t('projekte.task.field.assigned')}</Label>
              <select id="task-assigned" class={selectClass} bind:value={draft.assigned}>
                <option value="">{t('projekte.nobody')}</option>
                {#each [...team.values()] as member (member.id)}<option value={String(member.id)}>{memberName(member)}</option>{/each}
              </select>
            </div>
            <div class="space-y-1.5">
              <Label for="task-start">{t('projekte.field.start')}</Label>
              <Input id="task-start" type="date" bind:value={draft.start} />
            </div>
            <div class="space-y-1.5">
              <Label for="task-due">{t('projekte.task.field.due')}</Label>
              <Input id="task-due" type="date" bind:value={draft.due} aria-invalid={dateProblem ? 'true' : undefined} />
              {#if dateProblem}<p class="text-xs text-destructive">{t(dateProblem)}</p>{/if}
            </div>
          </div>
          {#if milestones.length}
            <div class="space-y-1.5">
              <Label for="task-milestone">{t('projekte.task.field.milestone')}</Label>
              <select id="task-milestone" class={selectClass} bind:value={draft.milestone}>
                <option value="">{t('projekte.milestone.none')}</option>
                {#each milestones as m (m.id)}<option value={m.id}>{m.title}</option>{/each}
              </select>
            </div>
          {/if}
          <div class="space-y-1.5">
            <Label for="task-description">{t('projekte.field.description')}</Label>
            <Textarea id="task-description" rows={4} bind:value={draft.description} />
          </div>
          <div class="flex items-center justify-between gap-2">
            <Label for="task-portal" class="flex items-center gap-1">
              {t('projekte.task.field.portal')}<InfoHint text={projectInPortal ? t('projekte.task.field.portalHint') : t('projekte.task.field.portalOff')} />
            </Label>
            <Switch id="task-portal" checked={draft.portal} onCheckedChange={(value) => (draft.portal = value)} />
          </div>
          <div class="flex gap-2">
            <Button type="submit" disabled={saving || !draft.title.trim() || !!dateProblem}>{t('common.save')}</Button>
            <Button type="button" variant="ghost" onclick={() => (open = false)}>{t('common.cancel')}</Button>
          </div>
        </form>

        <TaskAttachments {task} taskInPortal={projectInPortal && task.portal_visible} />

        <section class="space-y-4">
          <h2 class="flex items-center gap-1 text-sm font-medium">
            {t('projekte.comments.title')}<InfoHint text={t('projekte.comments.hint')} />
          </h2>
          {#if comments.length}
            <ul class="space-y-2">
              {#each comments as row (row.id)}
                <li class="group rounded-md border bg-muted/40 p-3 text-sm">
                  <div class="flex items-center justify-between gap-2 text-xs text-muted-foreground">
                    <span>{row.user_id != null ? memberName(team.get(row.user_id)) || t('projekte.comments.someone') : t('projekte.comments.someone')} · {new Date(row.created_at).toLocaleString(language.locale)}</span>
                    {#if row.user_id === me || staff}
                      <Hint text={t('projekte.comments.delete')}>
                        <Button variant="ghost" size="icon-sm" aria-label={t('projekte.comments.delete')} onclick={() => removeComment(row)}><Trash2 /></Button>
                      </Hint>
                    {/if}
                  </div>
                  <p class="mt-1 whitespace-pre-line">{row.body}</p>
                </li>
              {/each}
            </ul>
          {/if}
          <div class="space-y-1.5">
            <Label for="task-comment" class="sr-only">{t('projekte.comments.add')}</Label>
            <Textarea id="task-comment" rows={2} placeholder={t('projekte.comments.placeholder')} bind:value={comment} />
            <Button variant="outline" size="sm" disabled={!comment.trim()} onclick={send}>{t('projekte.comments.add')}</Button>
          </div>
        </section>
      </div>
    {/if}
  </Sheet.Content>
</Sheet.Root>
