<!--
  Zustand des Servers: Last, Arbeitsspeicher, Speicherplatz, Laufzeit. Echte
  Werte (`/api/dashboard/system`), nur für Administratoren; alle 15 Sekunden
  neu. Was das System nicht verrät, steht als „nicht verfügbar“ da.
-->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { formatBytes } from '#core/api/account.ts';
  import { loadSystem, percent, type SystemInfo } from './system';

  let { report }: WidgetProps = $props();
  let info = $state<SystemInfo | null>(null);
  let error = $state('');

  async function refresh() {
    try {
      info = await loadSystem();
      error = '';
      const worst = Math.max(cpu ?? 0, disk ?? 0, memory ?? 0);
      report(worst >= 90 ? { tone: 'error', label: t('dashboard.system.level.critical') } : worst >= 75 ? { tone: 'warning', label: t('dashboard.system.level.high') } : { tone: 'ok', label: t('dashboard.system.level.normal') });
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.system.noValues') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 15_000);
    return () => clearInterval(timer);
  });

  const cpu = $derived(
    info?.cpu.load && info.cpu.cores ? Math.min(100, Math.round((info.cpu.load[0] / info.cpu.cores) * 100)) : null
  );
  const memory = $derived(
    info?.memory?.available != null ? percent(info.memory.total - info.memory.available, info.memory.total) : null
  );
  const disk = $derived(info ? percent(info.disk.used, info.disk.total) : null);

  const tone = (v: number | null) => (v == null ? '' : v >= 90 ? '[&>*]:bg-destructive' : v >= 75 ? '[&>*]:bg-warning' : '');
</script>

{#if error}
  <WidgetNotice kind="error" text={t('dashboard.system.noValues')} detail={error} />
{:else if !info}
  <WidgetNotice kind="loading" text={t('dashboard.system.loading')} />
{:else}
  <div class="space-y-3 text-sm">
    {#each [
      { label: t('dashboard.system.cpu'), value: cpu, detail: info.cpu.load ? t('dashboard.system.cpuDetail', { load: info.cpu.load[0].toFixed(2), cores: info.cpu.cores ?? '–' }) : t('dashboard.system.unavailable') },
      { label: t('dashboard.system.memory'), value: memory, detail: info.memory ? (info.memory.available != null ? t('dashboard.system.usedOf', { used: formatBytes(info.memory.total - info.memory.available), total: formatBytes(info.memory.total) }) : t('dashboard.system.memoryTotalOnly', { total: formatBytes(info.memory.total) })) : t('dashboard.system.unavailable') },
      { label: t('dashboard.system.disk'), value: disk, detail: t('dashboard.system.freeOf', { free: formatBytes(info.disk.free), total: formatBytes(info.disk.total) }) }
    ] as row (row.label)}
      <div class="space-y-1" title={row.detail}>
        <div class="flex items-baseline justify-between gap-2">
          <span class="font-medium">{row.label}</span>
          <span class="tabular-nums text-muted-foreground">{row.value == null ? '–' : `${row.value} %`}</span>
        </div>
        <Progress value={row.value ?? 0} max={100} class="h-1.5 {tone(row.value)}" aria-label={row.value == null ? t('dashboard.system.ariaUnknown', { label: row.label }) : `${row.label} ${row.value} %`} />
      </div>
    {/each}
  </div>
{/if}
