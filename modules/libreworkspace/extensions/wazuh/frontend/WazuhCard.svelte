<script lang="ts">
  import { onMount } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { LEVEL_CLASS, agentDot, levelTone, loadWazuhOverview, wazuhDate, type WazuhOverview } from './api';

  /**
   * Wazuh in der Gesundheit (Platz `libreworkspace.health.security`, nur Administratoren): Agent
   * dieses Servers, Alarme der letzten 24 Stunden ab der eingestellten Stufe, zuletzt geänderte
   * Dateien. Alle 2 Minuten neu; nur lesend.
   */
  let data = $state<WazuhOverview | null>(null);
  let error = $state('');

  async function refresh() {
    try {
      data = await loadWazuhOverview();
      error = '';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 120_000);
    return () => clearInterval(timer);
  });

  const when = (value: string) =>
    wazuhDate(value)?.toLocaleString(language.locale, { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) ?? '–';
  const statusLabel = (status: string | undefined) =>
    t(`libreworkspace.wazuh.status.${['active', 'disconnected', 'never_connected', 'pending'].includes(status ?? '') ? status : 'unknown'}`);
  const files = $derived(data?.fim?.files ?? []);
  const alerts = $derived(data?.alerts?.alerts ?? []);
</script>

<div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h3 class="flex items-center gap-1.5 text-sm font-medium">
      Wazuh
      <InfoHint text={t('libreworkspace.wazuh.cardHint')} />
    </h3>
    {#if data?.agent}
      <span class="flex min-w-0 items-center gap-2 text-sm">
        <Hint text={statusLabel(data.agent.status)}>
          <span class="size-2.5 shrink-0 rounded-full {agentDot(data.agent.status)}" role="img" aria-label={statusLabel(data.agent.status)}></span>
        </Hint>
        <span class="truncate font-medium">{data.agent.name}</span>
        <span class="hidden text-muted-foreground sm:inline">{data.agent.version}</span>
      </span>
    {/if}
  </div>

  {#if error}
    <p class="text-sm text-muted-foreground">{error}</p>
  {:else if !data}
    <Skeleton class="h-24 w-full" />
  {:else if !data.configured}
    <div class="flex items-center gap-1.5 text-sm text-muted-foreground">
      {t('libreworkspace.wazuh.notConfigured')}
      <InfoHint text={t('libreworkspace.wazuh.notConfiguredHint')} />
    </div>
  {:else}
    {#if data.agent_error}
      <p class="text-sm text-destructive">{data.agent_error}</p>
    {:else if data.settings.api && !data.agent}
      <p class="text-sm text-muted-foreground">{t('libreworkspace.wazuh.noAgent', { name: data.settings.agent || '–' })}</p>
    {/if}
    {#if data.agent}
      <dl class="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        <div class="flex justify-between gap-2 sm:block">
          <dt class="text-muted-foreground">{t('libreworkspace.wazuh.agentState')}</dt>
          <dd class="sm:mt-0.5">{statusLabel(data.agent.status)}</dd>
        </div>
        <div class="flex justify-between gap-2 sm:block">
          <dt class="text-muted-foreground">{t('libreworkspace.wazuh.lastContact')}</dt>
          <dd class="tabular-nums sm:mt-0.5">{when(data.agent.last_keep_alive)}</dd>
        </div>
        <div class="flex justify-between gap-2 sm:block">
          <dt class="text-muted-foreground">{t('libreworkspace.wazuh.lastScan')}</dt>
          <dd class="tabular-nums sm:mt-0.5">{data.fim?.last_scan ? when(data.fim.last_scan.end || data.fim.last_scan.start) : '–'}</dd>
        </div>
      </dl>
    {/if}

    <div class="space-y-2">
      <h4 class="flex items-center gap-1.5 text-sm font-medium">
        {t('libreworkspace.wazuh.alerts', { level: data.settings.min_level })}
        {#if data.alerts}<span class="text-muted-foreground tabular-nums">{data.alerts.total}</span>{/if}
      </h4>
      {#if data.alerts_error}
        <p class="text-sm text-destructive">{data.alerts_error}</p>
      {:else if !data.alerts}
        <div class="flex items-center gap-1.5 text-sm text-muted-foreground">
          {t('libreworkspace.wazuh.noIndexer')}
          <InfoHint text={t('libreworkspace.wazuh.noIndexerHint')} />
        </div>
      {:else if !alerts.length}
        <p class="text-sm text-muted-foreground">{t('libreworkspace.wazuh.noAlerts')}</p>
      {:else}
        <ul class="divide-y rounded-md border">
          {#each alerts.slice(0, 15) as alert (alert.id)}
            <li class="flex items-start gap-3 px-3 py-2 text-sm">
              <Hint text={t('libreworkspace.wazuh.level', { level: alert.level })}>
                <span class="mt-0.5 inline-flex min-w-7 justify-center rounded px-1.5 text-xs font-medium tabular-nums {LEVEL_CLASS[levelTone(alert.level)]}">{alert.level}</span>
              </Hint>
              <div class="min-w-0 flex-1">
                <p class="break-words">{alert.description}</p>
                {#if alert.path}<p class="truncate font-mono text-xs text-muted-foreground">{alert.path}</p>{/if}
                <p class="text-xs text-muted-foreground tabular-nums sm:hidden">{when(alert.time)}</p>
              </div>
              <span class="hidden shrink-0 text-xs text-muted-foreground tabular-nums sm:inline">{when(alert.time)}</span>
            </li>
          {/each}
        </ul>
      {/if}
    </div>

    {#if files.length}
      <div class="space-y-2">
        <h4 class="text-sm font-medium">{t('libreworkspace.wazuh.files')}</h4>
        <ul class="divide-y rounded-md border">
          {#each files.slice(0, 8) as file (file.file)}
            <li class="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-3 py-2 text-sm">
              <span class="min-w-0 basis-full truncate font-mono text-xs sm:flex-1 sm:basis-auto">{file.file}</span>
              {#if file.changes != null}
                <Hint text={t('libreworkspace.wazuh.changes', { count: file.changes })}>
                  <span class="shrink-0 text-xs text-muted-foreground tabular-nums">{file.changes}×</span>
                </Hint>
              {/if}
              <span class="shrink-0 text-xs text-muted-foreground tabular-nums">{when(file.date)}</span>
            </li>
          {/each}
        </ul>
      </div>
    {/if}
  {/if}
</div>
