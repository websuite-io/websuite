<script lang="ts">
  import RecordNumber from '#core/design/RecordNumber.svelte';
  import { onMount } from 'svelte';
  import { get } from 'svelte/store';
  import { toast } from 'svelte-sonner';
  import { Bell, CheckCheck, ListTodo } from '@lucide/svelte';
  import { currentUser, requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Checkbox } from '#core/design/ui/checkbox/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { ToggleGroup } from '#core/design/ui/toggle-group/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { loadMyTasks, updateTask } from '../lib/api';
  import { taskBucket, taskStatus, type TaskBucket } from '../lib/status';
  import type { Task } from '../types';
  import NotifyDialog from '../components/NotifyDialog.svelte';

  /**
   * „Meine Aufgaben“ (Projekt 0.8): die Aufgaben des Kontos über alle Projekte - überfällig, heute,
   * diese Woche, später, ohne Frist. Abhaken geht hier; ein Klick öffnet die Aufgabe im Projekt. Die
   * Glocke oben schaltet die Meldungen des eigenen Kontos (0.9).
   */
  let notifyOpen = $state(false);
  let items = $state<Task[]>([]);
  let loading = $state(true);
  let scope = $state<'open' | 'done'>('open');

  onMount(async () => {
    if (!(await requireUser())) return;
    await load();
  });

  async function load() {
    loading = true;
    try {
      const rows = await loadMyTasks(Number(get(currentUser)?.id), scope === 'done');
      items = scope === 'done'
        ? rows.filter((r) => r.done).sort((a, b) => (b.done_at ?? '').localeCompare(a.done_at ?? '')).slice(0, 50)
        : rows;
    } catch (e) {
      toast.error(t('projekte.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  const BUCKETS: TaskBucket[] = ['overdue', 'today', 'week', 'later', 'none', 'done'];
  let groups = $derived(
    BUCKETS.map((bucket) => ({ bucket, items: items.filter((item) => taskBucket(item) === bucket) })).filter((g) => g.items.length)
  );

  async function toggle(task: Task, done: boolean) {
    try {
      await updateTask(task.id, { done });
      toast.success(t(done ? 'projekte.task.markedDone' : 'projekte.task.reopened', { title: task.title }));
      await load();
    } catch (e) {
      toast.error((e as Error).message);
    }
  }

  const date = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString(language.locale);
</script>

<PageShell>
  <div class="space-y-8">
    <div class="flex flex-wrap items-end justify-between gap-2">
      <div class="space-y-1">
        <h1 class="flex items-center gap-1 text-2xl font-bold tracking-tight">{t('projekte.mine.title')}<InfoHint text={t('projekte.mine.hint')} /></h1>
        {#if !loading}<p class="text-sm text-muted-foreground">{t('projekte.mine.count', { count: items.length })}</p>{/if}
      </div>
      <div class="flex items-center gap-2">
      <Hint text={t('projekte.notify.title')}>
        <Button variant="ghost" size="icon" aria-label={t('projekte.notify.title')} onclick={() => (notifyOpen = true)}><Bell size={16} /></Button>
      </Hint>
      <ToggleGroup
        label={t('projekte.mine.title')}
        value={scope}
        onchange={(v) => {
          scope = v;
          void load();
        }}
        options={[
          { value: 'open', label: t('projekte.mine.open'), icon: ListTodo },
          { value: 'done', label: t('projekte.mine.done'), icon: CheckCheck }
        ]}
      />
      </div>
    </div>

    {#if loading}
      <div class="space-y-2"><Skeleton class="h-12 w-full" /><Skeleton class="h-12 w-full" /></div>
    {:else if !groups.length}
      <div class="rounded-lg border border-dashed bg-card p-4 text-sm text-muted-foreground sm:p-5">{t('projekte.mine.none')}</div>
    {:else}
      {#each groups as group (group.bucket)}
        <section class="space-y-4">
          <h2 class="text-lg font-semibold tracking-tight {group.bucket === 'overdue' ? 'text-destructive' : ''}">
            {t(`projekte.mine.bucket.${group.bucket}`)} <span class="text-sm font-normal text-muted-foreground tabular-nums">{group.items.length}</span>
          </h2>
          <ul class="divide-y rounded-lg border bg-card">
            {#each group.items as task (task.id)}
              {@const state = taskStatus(task.status)}
              <li class="flex items-center gap-3 px-4 py-3 text-sm">
                <Checkbox checked={task.done} aria-label={task.title} onCheckedChange={(value) => toggle(task, value === true)} class="size-5" />
                <a href="/projekte/projekt/{task.project_id}?aufgabe={task.id}" class="min-w-0 flex-1">
                  <span class="block truncate font-medium {task.done ? 'text-muted-foreground line-through' : ''}">{task.title}</span>
                  <span class="block truncate text-xs text-muted-foreground">{task.project_name} · <RecordNumber value={task.project_display_id} copy={false} /></span>
                </a>
                <Hint text={t(state.labelKey)}>
                  <span class="size-2 shrink-0 rounded-full {state.dot}" role="img" aria-label={t(state.labelKey)}></span>
                </Hint>
                {#if task.due_date}
                  <span class="shrink-0 text-xs tabular-nums {group.bucket === 'overdue' ? 'font-medium text-destructive' : 'text-muted-foreground'}">{date(task.due_date)}</span>
                {/if}
              </li>
            {/each}
          </ul>
        </section>
      {/each}
    {/if}
  </div>
</PageShell>

<NotifyDialog bind:open={notifyOpen} />
