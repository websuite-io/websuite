<!-- Dienste und Module mit Zustand - echte Werte (`/api/dashboard/system`), nur für Administratoren. -->
<script lang="ts">
  import { inLanguage, t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { loadSystem, type SystemInfo } from './system';

  let { report }: WidgetProps = $props();
  let services = $state<SystemInfo['services'] | null>(null);
  let error = $state('');

  async function refresh() {
    try {
      services = (await loadSystem()).services;
      error = '';
      const down = services.filter((s) => !s.ok && !s.module).length;
      const off = services.filter((s) => !s.ok && s.module).length;
      report(
        down ? { tone: 'error', label: t('dashboard.system.down', { count: down }) } : off ? { tone: 'neutral', label: t('dashboard.system.off', { count: off }) } : { tone: 'ok', label: t('dashboard.system.allRunning') }
      );
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.system.noValues') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 30_000);
    return () => clearInterval(timer);
  });
</script>

{#if error}
  <WidgetNotice kind="error" text={t('dashboard.system.noValues')} detail={error} />
{:else if !services}
  <WidgetNotice kind="loading" text={t('dashboard.system.loading')} />
{:else}
  <ScrollArea class="h-full">
    <ul class="space-y-1.5 pr-2 text-sm">
      {#each services as service (service.name)}
        <li class="flex items-center gap-2">
          <span
            class="size-2 shrink-0 rounded-full {service.ok ? 'bg-success' : service.module ? 'bg-muted-foreground/40' : 'bg-destructive'}"
            aria-hidden="true"
          ></span>
          <span class="min-w-0 flex-1 truncate">{inLanguage(service, 'label')}</span>
          {#if !service.ok}
            <span class="text-xs text-muted-foreground">{t(service.module ? 'dashboard.system.serviceOff' : 'dashboard.system.serviceDown')}</span>
          {/if}
        </li>
      {/each}
    </ul>
  </ScrollArea>
{/if}
