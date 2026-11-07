<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { toast } from 'svelte-sonner';
  import { Eye, EyeOff, Flag, Trash2 } from '@lucide/svelte';
  import { createMilestone, createTask, deleteMilestone, deleteTask, updateMilestone, updateTask } from '../lib/api';
  import { memberName, taskStatus } from '../lib/status';
  import type { Milestone, Task, TeamMember } from '../types';

  /**
   * Die Aufgaben eines Projekts, nach Meilenstein gruppiert; Aufgaben ohne Meilenstein zuletzt.
   * Abhaken, anlegen (Eingabe + Enter), löschen; ein Klick auf den Titel öffnet die Aufgabe (`onopen`).
   * Der Punkt vorn zeigt den Status (Board, Projekt 0.8). Jede Änderung geht sofort an den Server und
   * meldet sich über `onchange` - die Seite lädt dann neu.
   *
   * Je Meilenstein ein Platz für Erweiterungen (`projekte.milestone`, etwa der Baustein mit „ausfüllen“), dazu
   * einer neben „Neuer Meilenstein“ (`projekte.milestones.add`, etwa „+ Baustein“). Die Zeile des Meilensteins
   * bricht um - ein Beitrag mit `basis-full` steht bei schmaler Breite unter dem Titel.
   */
  let {
    projectId,
    tasks,
    milestones,
    team,
    onopen,
    onchange
  }: {
    projectId: string;
    tasks: Task[];
    milestones: Milestone[];
    team: Map<number, TeamMember>;
    onopen: (task: Task) => void;
    onchange: () => void;
  } = $props();

  const today = new Date().toISOString().slice(0, 10);

  /** Der Text des neuen Eintrags je Gruppe (`''` = ohne Meilenstein). */
  let drafts = $state<Record<string, string>>({});
  let newMilestone = $state('');

  let groups = $derived([
    ...milestones.map((m) => ({ milestone: m as Milestone | null, key: m.id, items: tasks.filter((x) => x.milestone_id === m.id) })),
    { milestone: null, key: '', items: tasks.filter((x) => !x.milestone_id || !milestones.some((m) => m.id === x.milestone_id)) }
  ]);

  async function run(action: () => Promise<unknown>) {
    try {
      await action();
      onchange();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  function addTask(key: string) {
    const title = (drafts[key] ?? '').trim();
    if (!title) return;
    drafts[key] = '';
    void run(() => createTask({ project_id: projectId, milestone_id: key || null, title, position: tasks.length }));
  }

  function addMilestone() {
    const title = newMilestone.trim();
    if (!title) return;
    newMilestone = '';
    void run(() => createMilestone({ project_id: projectId, title, position: milestones.length }));
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '');
</script>

<div class="space-y-4">
  {#each groups as group (group.key)}
    {#if group.milestone || group.items.length || !milestones.length}
      <div class="space-y-1.5">
        {#if group.milestone}
          {@const m = group.milestone}
          <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
            <Flag size={14} class="shrink-0 {m.done ? 'text-success' : 'text-muted-foreground'}" />
            <p class="min-w-0 flex-1 truncate text-sm font-medium {m.done ? 'text-muted-foreground line-through' : ''}">
              {m.title}{#if m.due_date}<span class="font-normal text-muted-foreground">{' · '}{date(m.due_date)}</span>{/if}
            </p>
            <Contributions name="projekte.milestone" props={{ milestone: m, projectId }} />
            <Hint text={m.portal_visible ? t('projekte.milestone.portalOn') : t('projekte.milestone.portalOff')}>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label={m.portal_visible ? t('projekte.milestone.portalOn') : t('projekte.milestone.portalOff')}
                aria-pressed={m.portal_visible}
                onclick={() => run(() => updateMilestone(m.id, { portal_visible: !m.portal_visible }))}
              >
                {#if m.portal_visible}<Eye />{:else}<EyeOff class="text-muted-foreground" />{/if}
              </Button>
            </Hint>
            <Hint text={m.done ? t('projekte.milestone.reopen') : t('projekte.milestone.done')}>
              <Checkbox
                checked={m.done}
                aria-label={m.done ? t('projekte.milestone.reopen') : t('projekte.milestone.done')}
                onCheckedChange={(value) => run(() => updateMilestone(m.id, { done: value === true }))}
              />
            </Hint>
            <Hint text={t('projekte.milestone.delete')}>
              <Button variant="ghost" size="icon-sm" aria-label={t('projekte.milestone.delete')} onclick={() => run(() => deleteMilestone(m.id))}>
                <Trash2 />
              </Button>
            </Hint>
          </div>
        {:else if milestones.length}
          <p class="text-sm font-medium text-muted-foreground">{t('projekte.milestone.none')}</p>
        {/if}
        <ul class="space-y-0.5 {group.milestone ? 'pl-6' : ''}">
          {#each group.items as task (task.id)}
            {@const state = taskStatus(task.status)}
            <li class="group flex items-center gap-2 rounded-sm py-0.5 text-sm">
              <Checkbox
                checked={task.done}
                aria-label={task.title}
                onCheckedChange={(value) => run(() => updateTask(task.id, { done: value === true }))}
              />
              <Hint text={t(state.labelKey)}>
                <span class="size-2 shrink-0 rounded-full {state.dot}" role="img" aria-label={t(state.labelKey)}></span>
              </Hint>
              <button
                type="button"
                class="min-w-0 flex-1 truncate text-left hover:underline {task.done ? 'text-muted-foreground line-through' : ''}"
                onclick={() => onopen(task)}
              >{task.title}</button>
              {#if task.portal_visible}
                <Hint text={t('projekte.task.inPortal')}><Eye size={14} class="shrink-0 text-muted-foreground" aria-label={t('projekte.task.inPortal')} /></Hint>
              {/if}
              {#if task.assigned_to_id != null}<span class="hidden text-xs text-muted-foreground sm:inline">{memberName(team.get(task.assigned_to_id))}</span>{/if}
              {#if task.due_date}
                <span class="text-xs tabular-nums {!task.done && task.due_date < today ? 'font-medium text-destructive' : 'text-muted-foreground'}">{date(task.due_date)}</span>
              {/if}
              <Hint text={t('projekte.task.delete')}>
                <Button variant="ghost" size="icon-sm" aria-label={t('projekte.task.delete')} onclick={() => run(() => deleteTask(task.id))}>
                  <Trash2 />
                </Button>
              </Hint>
            </li>
          {/each}
          <li>
            <Input
              class="h-8"
              placeholder={t('projekte.task.add')}
              bind:value={drafts[group.key]}
              onkeydown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  addTask(group.key);
                }
              }}
            />
          </li>
        </ul>
      </div>
    {/if}
  {/each}
  <div class="flex items-center gap-2">
    <Input
      class="h-8 min-w-0 flex-1"
      placeholder={t('projekte.milestone.add')}
      bind:value={newMilestone}
      onkeydown={(e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          addMilestone();
        }
      }}
    />
    <Contributions name="projekte.milestones.add" props={{ projectId, position: milestones.length, onchange }} />
  </div>
</div>
