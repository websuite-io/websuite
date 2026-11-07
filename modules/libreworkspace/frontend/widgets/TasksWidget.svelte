<!-- Die Warteschlange von Libre Workspace - was läuft, was wartet, was zuletzt scheiterte. Nur Administratoren. -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { loadTasks, type TaskSummary } from '../lib/api';
  import { taskLabel } from '../lib/health';

  let { report, size }: WidgetProps = $props();
  let tasks = $state<TaskSummary[] | null>(null);
  let error = $state('');

  const active = $derived(tasks?.filter((t) => t.status !== 'completed') ?? []);
  const failed = $derived(tasks?.filter((t) => t.status === 'completed' && !t.success && !t.cancelled) ?? []);

  async function refresh() {
    try {
      tasks = (await loadTasks()).tasks;
      error = '';
      report(active.length ? { tone: 'neutral', label: t('libreworkspace.ws.widget.activeCount', { count: active.length }) } : { tone: 'ok', label: t('libreworkspace.ws.widget.quiet') });
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('libreworkspace.ws.health.unreachable') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 10_000);
    return () => clearInterval(timer);
  });
</script>

{#if error}
  <p class="text-sm text-muted-foreground">{error}</p>
{:else if !tasks}
  <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt2')}</p>
{:else}
  <div class="flex h-full flex-col gap-2 text-sm">
    <p><span class="text-3xl font-semibold tabular-nums">{active.length}</span> <span class="text-muted-foreground">{t('libreworkspace.ws.widget.active')}</span></p>
    {#if size.h >= 2}
      <ul class="space-y-1">
        {#each [...active, ...failed].slice(0, 4) as task (task.id)}
          <li class="flex items-center justify-between gap-2">
            <span class="truncate">{task.name}</span>
            <span class="shrink-0 text-xs {task.status === 'completed' ? 'text-destructive' : 'text-muted-foreground'}">
              {t(taskLabel(task.status, task.success, task.cancelled))}

            </span>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
{/if}
