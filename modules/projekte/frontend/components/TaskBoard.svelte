<script lang="ts">
  import { toast } from 'svelte-sonner';
  import { Input } from '#core/design/ui/input/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { createTask, updateTask } from '../lib/api';
  import { TASK_STATUSES, boardColumns, memberName, moveTask } from '../lib/status';
  import type { Task, TaskStatus, TeamMember } from '../types';

  /**
   * Die Aufgaben eines Projekts als Board (Projekt 0.8): eine Spalte je Status. Eine Karte zieht man in
   * eine andere Spalte oder an eine andere Stelle; mit der Tastatur öffnet Enter die Aufgabe, dort wählt
   * man den Status. Auf dem Handy stehen die Spalten untereinander.
   */
  let {
    projectId,
    tasks,
    team,
    onopen,
    onchange
  }: {
    projectId: string;
    tasks: Task[];
    team: Map<number, TeamMember>;
    onopen: (task: Task) => void;
    onchange: () => void;
  } = $props();

  let columns = $derived(boardColumns(tasks));
  let dragging = $state<Task | null>(null);
  let target = $state<TaskStatus | null>(null);
  let draft = $state('');

  async function drop(status: TaskStatus, before: Task | null) {
    const task = dragging;
    dragging = null;
    target = null;
    if (!task) return;
    const changes = moveTask(tasks, task, status, before);
    if (!changes.length) return;
    try {
      for (const change of changes) await updateTask(change.id, change.patch);
      if (task.status !== status) toast.success(t('projekte.board.moved', { title: task.title, status: t(TASK_STATUSES.find((s) => s.value === status)!.labelKey) }));
    } catch (e) {
      toast.error((e as Error).message);
    }
    onchange();
  }

  async function add() {
    const title = draft.trim();
    if (!title) return;
    draft = '';
    try {
      await createTask({ project_id: projectId, title, status: 'open', position: (columns.get('open') ?? []).length });
      onchange();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const today = new Date().toISOString().slice(0, 10);
  const date = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale);
</script>

<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
  {#each TASK_STATUSES as column (column.value)}
    {@const items = columns.get(column.value) ?? []}
    <section
      class="min-w-0 space-y-2 rounded-md border bg-muted/40 p-3 {target === column.value ? 'ring-2 ring-ring' : ''}"
      aria-label={t(column.labelKey)}
      ondragover={(e) => {
        if (!dragging) return;
        e.preventDefault();
        target = column.value;
      }}
      ondragleave={() => (target = target === column.value ? null : target)}
      ondrop={(e) => {
        e.preventDefault();
        void drop(column.value, null);
      }}
    >
      <h3 class="flex items-center gap-2 text-sm font-medium">
        <span class="size-2 shrink-0 rounded-full {column.dot}" aria-hidden="true"></span>{t(column.labelKey)}
        <span class="text-xs font-normal text-muted-foreground tabular-nums">{items.length}</span>
      </h3>
      <ul class="space-y-2">
        {#each items as task (task.id)}
          <li
            draggable="true"
            ondragstart={(e) => {
              dragging = task;
              e.dataTransfer?.setData('text/plain', task.id);
            }}
            ondragend={() => ((dragging = null), (target = null))}
            ondragover={(e) => {
              if (dragging) e.preventDefault();
            }}
            ondrop={(e) => {
              e.preventDefault();
              e.stopPropagation();
              void drop(column.value, task);
            }}
            class={dragging?.id === task.id ? 'opacity-50' : ''}
          >
            <button
              type="button"
              class="w-full cursor-grab rounded-md border bg-card p-2 text-left text-sm shadow-xs hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
              onclick={() => onopen(task)}
            >
              <span class="block break-words {task.done ? 'text-muted-foreground line-through' : ''}">{task.title}</span>
              {#if task.assigned_to_id != null || task.due_date}
                <span class="mt-1 flex flex-wrap items-center justify-between gap-x-2 text-xs text-muted-foreground">
                  <span class="truncate">{task.assigned_to_id != null ? memberName(team.get(task.assigned_to_id)) : ''}</span>
                  {#if task.due_date}
                    <span class="tabular-nums {!task.done && task.due_date < today ? 'font-medium text-destructive' : ''}">{date(task.due_date)}</span>
                  {/if}
                </span>
              {/if}
            </button>
          </li>
        {/each}
      </ul>
      {#if column.value === 'open'}
        <Input
          class="h-8 bg-card"
          placeholder={t('projekte.task.add')}
          aria-label={t('projekte.task.add')}
          bind:value={draft}
          onkeydown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              void add();
            }
          }}
        />
      {/if}
    </section>
  {/each}
</div>
