<script lang="ts">
  import { onMount } from 'svelte';
  import { LoaderCircle } from '@lucide/svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { get } from 'svelte/store';
  import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';
  import { loadInfo } from '../lib/api';
  import { tasksAvailable } from '../lib/tasksAvailable.svelte.ts';

  /**
   * Die Statusmarke der Aufgaben an der Glocke (Platz `core.notifications.status`) - Aufgaben und
   * Meldungen sind ein Symbol in der Kopfzeile statt zwei. Nur für Administratoren, denn nur sie
   * dürfen Aufgaben sehen. Still, solange nichts los ist: laufen Aufgaben, dreht sich ein kleiner Ring
   * an der Glocke; ist eine in der letzten Stunde gescheitert, steht ein roter Punkt. Die Liste steht
   * im Menü der Glocke (`TasksPanel.svelte`).
   */
  onMount(() => {
    let stop: (() => void) | undefined;
    let gone = false;
    // Ohne Adminrecht gar nicht erst fragen - das Modul Server antwortet dann mit 403.
    if (!get(currentUser)?.is_staff) return;
    void loadInfo()
      .then((info) => {
        if (gone || !info.is_staff) return;
        tasksAvailable.on = true;
        stop = taskStore.watch();
      })
      .catch(() => {
        // Ohne Erweiterung keine Marke.
      });
    return () => {
      gone = true;
      tasksAvailable.on = false;
      stop?.();
    };
  });

  const active = $derived(taskStore.active);
  const failedRecently = $derived(
    taskStore.tasks.some(
      (task) =>
        task.status === 'completed' &&
        task.success === false &&
        !task.cancelled &&
        task.created_at !== null &&
        Date.now() - new Date(task.created_at).getTime() < 3_600_000
    )
  );
</script>

{#if active.length}
  <span
    class="bg-background ring-border absolute -right-0.5 -bottom-0.5 flex size-4 items-center justify-center rounded-full ring-1"
    aria-hidden="true"
  >
    <LoaderCircle class="text-primary size-3 animate-spin" />
  </span>
  <span class="sr-only">{t('libreworkspace.ws.indicator.activeLabel', { count: active.length })}</span>
{/if}
{#if failedRecently}
  <span class="bg-destructive ring-background absolute top-1.5 left-1.5 size-2 rounded-full ring-2" aria-hidden="true"></span>
{/if}
