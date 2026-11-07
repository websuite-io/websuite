<script lang="ts">
  import { onMount } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { ApiError, getAppDocker, type DockerService } from '#modules/libreworkspace/frontend/ws/api/client.ts';

  /**
   * Die Container einer App, nur lesend: Zustand, Image, Version der Software und Laufzeit
   * (Node.js, PHP …) - aus `docker inspect` (`server/websuite/api/container_versions.py`).
   * Der erste Teil des Bereichs „Docker“ im App-Fenster (Libre Workspace 0.2).
   */
  let { appId }: { appId: string } = $props();

  let services = $state<DockerService[] | null>(null);
  let error = $state<string | null>(null);

  onMount(async () => {
    try {
      const status = await getAppDocker(appId);
      services = status.services;
      error = status.error;
    } catch (e) {
      error = e instanceof ApiError ? t(e.detail ?? e.code) : String(e);
      services = [];
    }
  });

  const stateText = (state: string) =>
    state === 'running' || state === 'exited'
      ? t(`libreworkspace.containers.state.${state}`)
      : t('libreworkspace.containers.state.other', { state });
</script>

<section class="space-y-4">
  <div class="flex items-center gap-1.5">
    <h3 class="text-lg font-semibold tracking-tight">{t('libreworkspace.containers.title')}</h3>
    <InfoHint text={t('libreworkspace.containers.hint')} />
  </div>
  {#if services === null}
    <p class="text-sm text-muted-foreground">{t('libreworkspace.containers.loading')}</p>
  {:else}
    {#if error}<p class="text-sm text-destructive">{error}</p>{/if}
    {#if services.length}
      <ul class="divide-y rounded-lg border bg-card">
        {#each services as service (service.container || service.name)}
          <li class="flex flex-wrap items-center gap-x-3 gap-y-1.5 p-3">
            <Hint text={stateText(service.state)}>
              <span
                class="size-2 shrink-0 rounded-full {service.state === 'running' ? 'bg-success' : service.state === 'exited' ? 'bg-muted-foreground/40' : 'bg-warning'}"
                role="img"
                aria-label={stateText(service.state)}
              ></span>
            </Hint>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-medium">{service.name}</p>
              <p class="truncate font-mono text-xs text-muted-foreground">{service.image}</p>
            </div>
            <!-- Am Handy in eigener Zeile unter dem Namen, sonst rechts daneben. -->
            <div class="flex w-full flex-wrap items-center gap-1.5 pl-5 sm:w-auto sm:pl-0">
              {#if service.version}
                {#if service.version_source === 'label'}
                  <Hint text={t('libreworkspace.containers.versionFromLabel')}><Badge variant="secondary">{service.version}</Badge></Hint>
                {:else}
                  <Badge variant="secondary">{service.version}</Badge>
                {/if}
              {/if}
              {#each service.runtimes ?? [] as runtime (runtime.name)}
                <Badge variant="outline">{runtime.name} {runtime.version}</Badge>
              {/each}
            </div>
          </li>
        {/each}
      </ul>
    {:else if !error}
      <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('libreworkspace.containers.empty')}</p>
    {/if}
  {/if}
</section>
