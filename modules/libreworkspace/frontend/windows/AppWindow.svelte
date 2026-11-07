<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import type { WindowProps } from '#core/shell/windows.ts';
  import { Alert, AlertDescription } from '#core/design/ui/alert/index.ts';
  import AppOverview from '#modules/libreworkspace/frontend/ws/components/app/AppOverview.svelte';
  import AppContainers from '#modules/libreworkspace/frontend/ws/components/app/AppContainers.svelte';
  import { ApiError, getApp, type AppDetail } from '#modules/libreworkspace/frontend/ws/api/client.ts';
  import { taskStore } from '#modules/libreworkspace/frontend/ws/tasks.svelte.ts';

  /**
   * Eine App von Libre Workspace - Fensterart `libreworkspace.app`, und ohne
   * Desktop als Seite unter `/libreworkspace/app/<id>`.
   *
   * Aus `AppWindow.svelte` im WebSuite-Frontend, aber nur mit dem Bereich
   * „Übersicht“: Beschreibung, Aktionen mit Bestätigung, Fortschritt, nächtliche
   * Updates, dazu die Container mit Version und Laufzeit. Einstellungen, `.env`, Dateien und der
   * Rest von Docker kommen mit 0.2.
   */
  let { params, setTitle }: Partial<WindowProps<{ appId?: string }>> & { params: { appId?: string } } = $props();

  let app = $state<AppDetail | null>(null);
  let error = $state<string | null>(null);
  let advanced = $state(false);
  let taskId = $state<string | null>(null);

  async function load() {
    if (!params.appId) return;
    try {
      const next = await getApp(params.appId);
      app = next;
      setTitle?.(next.name);
      if (next.installed) advanced = true;
      // Eine Aufgabe, die schon lief, als das Fenster aufging.
      if (!taskId && next.task) taskId = next.task.id;
      error = null;
    } catch (e) {
      error = e instanceof ApiError ? t(e.detail ?? e.code) : String(e);
    }
  }

  onMount(async () => {
    await load();
    taskStore.enable(true);
  });
</script>

<div class="flex h-full flex-col overflow-auto p-4">
  {#if error}
    <Alert variant="destructive"><AlertDescription>{error}</AlertDescription></Alert>
  {:else if !app}
    <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt')}</p>
  {:else}
    <AppOverview
      {app}
      {advanced}
      onAdvanced={(open) => (advanced = open)}
      onSection={() => toast.info(t('libreworkspace.ws.app.nextVersion'))
}
      {taskId}
      onTaskStarted={(id) => {
        taskId = id;
        void load();
      }}
      onReload={load}
    />
    {#if app.installed && app.compose}
      <div class="mt-8"><AppContainers appId={app.id} /></div>
    {/if}
  {/if}
</div>
