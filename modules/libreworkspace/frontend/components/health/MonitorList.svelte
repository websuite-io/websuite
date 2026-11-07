<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import type { HealthApp, Monitor } from '../../lib/healthApi';

  /**
   * Monitore von außen - heute aus Uptime Kuma (Erweiterung `libreworkspace.uptimekuma`). Das Modul
   * kennt nur ihre Form; ist die Erweiterung aus, ist die Liste leer und fehlt.
   */
  let { monitors, errors, apps }: { monitors: Monitor[]; errors: string[]; apps: HealthApp[] } = $props();

  const DOT: Record<Monitor['state'], string> = {
    up: 'bg-success',
    down: 'bg-destructive',
    pending: 'bg-warning',
    maintenance: 'bg-muted-foreground/40'
  };
  const appName = (id: string) => apps.find((a) => a.id === id)?.name ?? id;
</script>

{#if monitors.length || errors.length}
  <div class="space-y-2">
    <h3 class="text-sm font-medium">{t('libreworkspace.gesundheit.monitors')}</h3>
    {#if errors.length}
      <p class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.monitorError')}</p>
    {/if}
    {#if monitors.length}
      <ul class="divide-y rounded-lg border bg-card px-3 sm:px-4">
        {#each monitors as monitor (`${monitor.source}:${monitor.name}`)}
          {@const label = t(`libreworkspace.gesundheit.monitor.${monitor.state}`)}
          <li class="flex flex-wrap items-center gap-x-3 gap-y-1 py-2 text-sm">
            <Hint text={label}>
              <span class="size-2 shrink-0 rounded-full {DOT[monitor.state]}" role="img" aria-label={label}></span>
            </Hint>
            <span class="min-w-0 flex-1 truncate">{monitor.name}</span>
            <span class="flex flex-wrap items-center gap-x-3 text-xs text-muted-foreground tabular-nums">
              {#if monitor.app}<span>{appName(monitor.app)}</span>{/if}
              {#if monitor.response_ms != null}<span>{t('libreworkspace.gesundheit.responseMs', { ms: monitor.response_ms })}</span>{/if}
            </span>
          </li>
        {/each}
      </ul>
    {/if}
  </div>
{/if}
