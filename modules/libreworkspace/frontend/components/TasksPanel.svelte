<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { CircleCheck, CircleX, Clock, LoaderCircle } from '@lucide/svelte';
  import * as Attachment from '#core/design/ui/attachment/index.ts';
  import type { TaskSummary } from '#modules/libreworkspace/frontend/ws/api/client.ts';
  import { openTaskCenter, taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';
  import { appIconUrl } from '../lib/api';
  import { tasksAvailable } from '../lib/tasksAvailable.svelte.ts';

  /**
   * Die Aufgaben des Servers im Menü der Glocke (Platz `core.notifications.panel`), über den
   * Meldungen. Laufende und die letzten fertigen als Attachment (shadcn-svelte, `ui/attachment`) -
   * wartet, läuft (schimmert), gescheitert, fertig -; „Alle Aufgaben“ öffnet das Task Center als
   * Fenster. Fehlt der Server oder das Recht, steht hier nichts (`tasksAvailable`).
   */
  let { close }: { close: () => void } = $props();

  const active = $derived(taskStore.active);
  const finished = $derived(
    taskStore.tasks
      .filter((t) => t.status === 'completed')
      .sort((a, b) => (b.created_at ?? '').localeCompare(a.created_at ?? ''))
      .slice(0, 3)
  );

  /** Zustand einer Aufgabe als Zustand des Attachment-Bausteins (shadcn-svelte). */
  function stateOf(task: TaskSummary): 'idle' | 'processing' | 'error' | 'done' {
    if (task.status === 'queued') return 'idle';
    if (task.status === 'running') return 'processing';
    return task.success && !task.cancelled ? 'done' : 'error';
  }

  function describe(task: TaskSummary): string {
    if (task.status === 'queued') return t('libreworkspace.ws.progress.waiting');
    if (task.status === 'running') return t('libreworkspace.ws.indicator.running');
    if (task.cancelled) return t('libreworkspace.ws.tasks.cancelled');
    return task.success ? t('libreworkspace.ws.progress.done') : t('libreworkspace.ws.indicator.failed');
  }

  let brokenIcons = $state<Set<string>>(new Set());

  function show(id?: string) {
    close();
    openTaskCenter(id ?? null);
  }
</script>

<!-- Eine Aufgabe als Attachment (shadcn-svelte): Logo, Name, Zustand; die Karte öffnet sie. -->
{#snippet row(task: TaskSummary)}
  {@const zustand = stateOf(task)}
  <Attachment.Root state={zustand} size="sm" class="w-full min-w-0">
    <Attachment.Media variant={task.app_id && !brokenIcons.has(task.app_id) ? 'image' : 'icon'}>
      {#if task.app_id && !brokenIcons.has(task.app_id)}
        <img
          src={appIconUrl(task.app_id)}
          alt=""
          class="size-full object-contain p-1"
          onerror={() => (brokenIcons = new Set([...brokenIcons, task.app_id ?? '']))}
        />
      {:else if zustand === 'processing'}
        <LoaderCircle class="animate-spin" />
      {:else if zustand === 'idle'}
        <Clock />
      {:else if zustand === 'error'}
        <CircleX />
      {:else}
        <CircleCheck />
      {/if}
    </Attachment.Media>
    <Attachment.Content>
      <Attachment.Title>{task.name}</Attachment.Title>
      <Attachment.Description>{describe(task)}</Attachment.Description>
    </Attachment.Content>
    <Attachment.Trigger aria-label={t('libreworkspace.ws.indicator.open', { name: task.name })} onclick={() => show(task.id)} />
  </Attachment.Root>
{/snippet}

{#if tasksAvailable.on}
  <section class="mb-2 border-b pb-2" aria-label={t('libreworkspace.ui.aufgaben')}>
    <p class="px-2 pt-1 pb-2 text-sm font-medium">{t('libreworkspace.ui.aufgaben')}</p>

    {#if active.length}
      <ul class="space-y-1.5">
        {#each active.slice(0, 5) as task (task.id)}
          <li>{@render row(task)}</li>
        {/each}
      </ul>
    {:else}
      <p class="text-muted-foreground px-2 py-1.5 text-sm">{t('libreworkspace.ui.geradeLaeuftNichts')}</p>
    {/if}

    {#if finished.length}
      <ul class="mt-2 space-y-1.5">
        {#each finished as task (task.id)}
          <li>{@render row(task)}</li>
        {/each}
      </ul>
    {/if}

    <button type="button" class="hover:bg-accent mt-1 w-full rounded-md px-2 py-1.5 text-left text-sm font-medium" onclick={() => show()}>
      {t('libreworkspace.ui.alleAufgaben')}
    </button>
  </section>
{/if}
