<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import TaskCenter from '#modules/libreworkspace/frontend/ws/components/TaskCenter.svelte';
  import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

  /** Die Warteschlange von Libre Workspace - das Aufgaben-Center aus WebSuite, als Seite. */
  let ready = $state(false);
  onMount(async () => {
    ready = Boolean(await requireUser());
    // Im WebSuite-Frontend schaltete die Statusleiste die Abfrage ein - die gibt es hier nicht.
    if (ready) taskStore.enable(true);
  });
</script>

<svelte:head><title>{t('libreworkspace.server.tasksTitle')}</title></svelte:head>

<PageShell>
  <h1 class="mb-4 text-2xl font-bold tracking-tight">{t('libreworkspace.ui.aufgaben')}</h1>
  {#if ready}<TaskCenter />{/if}
</PageShell>
