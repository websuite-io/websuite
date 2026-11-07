<script lang="ts">
  import { untrack } from 'svelte';
  import { SvelteSet } from 'svelte/reactivity';
  import { toast } from 'svelte-sonner';
  import { ChevronDown, Eye, EyeOff, Trash2 } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import Contributions from '#core/shell/Contributions.svelte';
  import { createMilestone, createTask, deleteMilestone, updateMilestone, updateTask } from '../lib/api';
  import { MILESTONE_STATES, memberName, milestoneState, taskStatus, tasksByMilestone } from '../lib/status';
  import type { Milestone, Task, TeamMember } from '../types';

  /**
   * Die Standardansicht eines Projekts: nur die Meilensteine, je Zeile Stand (Punkt), Name, erledigte von allen
   * Aufgaben und Frist; daneben der Platz `projekte.milestone` (etwa der Baustein mit „… ausfüllen“). Ein Klick
   * klappt den Meilenstein auf: Status und Frist ändern, die Aufgaben abhaken (offene zuerst), „Aufgabe
   * hinzufügen“, und der Platz `projekte.milestone.open` - Knöpfe wie „In Deck öffnen“ von Erweiterungen.
   * Aufgaben ohne Meilenstein stehen als eigener Eintrag darunter. Geschrieben wird über `/api/db` wie in der
   * Liste (dieselben Rechte); `onchange` lädt die Seite neu, aufgeklappt bleibt, was aufgeklappt war.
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
  /** Aufgeklappt (`''` = ohne Meilenstein). Ohne Meilensteine steht der eine Eintrag gleich offen. */
  const expanded = new SvelteSet<string>(untrack(() => (milestones.length ? [] : [''])));
  let drafts = $state<Record<string, string>>({});
  let newMilestone = $state('');

  let groups = $derived(tasksByMilestone(milestones, tasks));
  let loose = $derived(groups.get('') ?? []);

  function toggle(key: string) {
    if (expanded.has(key)) expanded.delete(key);
    else expanded.add(key);
  }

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
    void run(async () => {
      const created = await createMilestone({ project_id: projectId, title, position: milestones.length });
      if (created?.id) expanded.add(created.id);
    });
  }

  function check(task: Task, done: boolean) {
    void run(async () => {
      await updateTask(task.id, { done });
      toast.success(t(done ? 'projekte.task.markedDone' : 'projekte.task.reopened', { title: task.title }));
    });
  }

  const date = (iso: string | null) => (iso ? new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale) : '');
  const selectClass = 'h-8 rounded-md border border-input bg-background px-2 text-sm';
</script>

{#snippet taskRows(key: string, items: Task[])}
  <ul class="space-y-0.5">
    {#each items as task (task.id)}
      {@const state = taskStatus(task.status)}
      <li class="flex items-center gap-2 py-0.5 text-sm pointer-coarse:min-h-11">
        <Checkbox checked={task.done} aria-label={task.title} onCheckedChange={(value) => check(task, value === true)} />
        <Hint text={t(state.labelKey)}>
          <span class="size-2 shrink-0 rounded-full {state.dot}" role="img" aria-label={t(state.labelKey)}></span>
        </Hint>
        <button
          type="button"
          class="min-w-0 flex-1 truncate text-left hover:underline {task.done ? 'text-muted-foreground line-through' : ''}"
          onclick={() => onopen(task)}
        >{task.title}</button>
        {#if task.assigned_to_id != null}<span class="hidden text-xs text-muted-foreground sm:inline">{memberName(team.get(task.assigned_to_id))}</span>{/if}
        {#if task.due_date}
          <span class="text-xs tabular-nums {!task.done && task.due_date < today ? 'font-medium text-destructive' : 'text-muted-foreground'}">{date(task.due_date)}</span>
        {/if}
      </li>
    {/each}
    <li>
      <Input
        class="h-8"
        placeholder={t('projekte.task.add')}
        aria-label={t('projekte.task.add')}
        bind:value={drafts[key]}
        onkeydown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            addTask(key);
          }
        }}
      />
    </li>
  </ul>
{/snippet}

{#snippet counter(items: Task[])}
  {@const done = items.filter((x) => x.done).length}
  <span class="shrink-0 text-xs tabular-nums text-muted-foreground" aria-label={t('projekte.progress', { done, total: items.length })}>{done}/{items.length}</span>
{/snippet}

<div class="space-y-4">
  <ul class="divide-y rounded-lg border bg-card">
    {#each milestones as m (m.id)}
      {@const items = groups.get(m.id) ?? []}
      {@const state = MILESTONE_STATES[milestoneState(m, items)]}
      {@const open = expanded.has(m.id)}
      <li data-milestone={m.id}>
        <div class="flex flex-wrap items-center gap-x-2 gap-y-1 px-3 py-2">
          <Hint text={t(state.labelKey)}>
            <span class="size-2.5 shrink-0 rounded-full {state.dot}" role="img" aria-label={t(state.labelKey)}></span>
          </Hint>
          <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-2 rounded-sm text-left text-sm pointer-coarse:min-h-11"
            aria-expanded={open}
            onclick={() => toggle(m.id)}
          >
            <span class="min-w-0 flex-1 truncate font-medium {m.done ? 'text-muted-foreground' : ''}">{m.title}</span>
            {@render counter(items)}
            {#if m.due_date}
              <span class="shrink-0 text-xs tabular-nums {state === MILESTONE_STATES.overdue ? 'font-medium text-destructive' : 'text-muted-foreground'}">{date(m.due_date)}</span>
            {/if}
            <ChevronDown size={16} class="shrink-0 text-muted-foreground transition-transform duration-150 {open ? 'rotate-180' : ''}" />
          </button>
          <Contributions name="projekte.milestone" props={{ milestone: m, projectId }} />
        </div>
        {#if open}
          <div class="space-y-3 px-3 pb-3 sm:pl-8">
            <div class="flex flex-wrap items-end gap-2">
              <div class="space-y-1.5">
                <Label for="milestone-state-{m.id}">{t('projekte.field.status')}</Label>
                <select
                  id="milestone-state-{m.id}"
                  class={selectClass}
                  value={m.done ? 'done' : 'open'}
                  onchange={(e) => run(() => updateMilestone(m.id, { done: e.currentTarget.value === 'done' }))}
                >
                  <option value="open">{t('projekte.milestone.state.open')}</option>
                  <option value="done">{t('projekte.milestone.state.reached')}</option>
                </select>
              </div>
              <div class="space-y-1.5">
                <Label for="milestone-due-{m.id}">{t('projekte.task.field.due')}</Label>
                <Input
                  id="milestone-due-{m.id}"
                  type="date"
                  class="h-8 w-40"
                  value={m.due_date ?? ''}
                  onchange={(e) => run(() => updateMilestone(m.id, { due_date: e.currentTarget.value || null }))}
                />
              </div>
              <div class="ml-auto flex flex-wrap items-center gap-2">
                <!-- „Öffnen in …“ von Erweiterungen, etwa Nextcloud Deck (`projekte.deck`). -->
                <Contributions name="projekte.milestone.open" props={{ milestone: m, projectId }} />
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
                <Hint text={t('projekte.milestone.delete')}>
                  <Button variant="ghost" size="icon-sm" aria-label={t('projekte.milestone.delete')} onclick={() => run(() => deleteMilestone(m.id))}>
                    <Trash2 />
                  </Button>
                </Hint>
              </div>
            </div>
            {@render taskRows(m.id, items)}
          </div>
        {/if}
      </li>
    {/each}
    {#if loose.length || !milestones.length}
      {@const open = expanded.has('')}
      <li data-milestone="">
        <div class="flex items-center gap-2 px-3 py-2">
          <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-2 rounded-sm text-left text-sm pointer-coarse:min-h-11"
            aria-expanded={open}
            onclick={() => toggle('')}
          >
            <span class="min-w-0 flex-1 truncate text-muted-foreground">{t('projekte.milestone.none')}</span>
            {@render counter(loose)}
            <ChevronDown size={16} class="shrink-0 text-muted-foreground transition-transform duration-150 {open ? 'rotate-180' : ''}" />
          </button>
        </div>
        {#if open}
          <div class="px-3 pb-3 sm:pl-8">{@render taskRows('', loose)}</div>
        {/if}
      </li>
    {/if}
  </ul>
  <div class="flex items-center gap-2">
    <Input
      class="h-8 min-w-0 flex-1"
      placeholder={t('projekte.milestone.add')}
      aria-label={t('projekte.milestone.add')}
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
