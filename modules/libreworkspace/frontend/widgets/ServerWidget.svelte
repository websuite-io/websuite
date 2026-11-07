<!-- Auslastung des Servers von Libre Workspace - CPU, RAM, Platten; alle 15 Sekunden neu. Schwellen wie auf der Seite „Gesundheit“ (85 / 95 %). -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { loadStatus, type SystemStatus } from '../lib/api';
  import { TONE_BAR, usageTone } from '../lib/serverHealth';

  let { report, size }: WidgetProps = $props();
  let status = $state<SystemStatus | null>(null);
  let error = $state('');

  async function refresh() {
    try {
      status = await loadStatus();
      error = '';
      const worst = Math.max(status.cpu_percent ?? 0, status.ram?.percent ?? 0, ...status.disks.map((d) => d.used_percent), 0);
      report(
        usageTone(worst) === 'critical'
          ? { tone: 'error', label: t('libreworkspace.ws.widget.critical') }
          : usageTone(worst) === 'warn'
            ? { tone: 'warning', label: t('libreworkspace.ws.widget.high') }
            : { tone: 'ok', label: t('libreworkspace.ws.widget.normal') }
      );
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('libreworkspace.ws.widget.noValues') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 15_000);
    return () => clearInterval(timer);
  });

  const tone = (v: number | null | undefined) => TONE_BAR[usageTone(v)];
  // Klein nur die Hauptplatte, ab zwei Reihen alle Platten.
  const disks = $derived(
    status
      ? size.h >= 2 && status.disks.length > 1
        ? status.disks.map((d) => ({ label: d.mountpoint, value: d.used_percent as number | null | undefined }))
        : [{ label: t('libreworkspace.server.storage'), value: status.primary_disk?.used_percent }]
      : []
  );
</script>

{#if error}
  <p class="text-sm text-muted-foreground">{error}</p>
{:else if !status}
  <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt2')}</p>
{:else}
  <div class="space-y-3 text-sm">
    {#each [
      { label: 'CPU', value: status.cpu_percent },
      { label: t('libreworkspace.hardware.ram'), value: status.ram?.percent },
      ...disks

    ] as row (row.label)}
      <div class="space-y-1">
        <div class="flex items-baseline justify-between gap-2">
          <span class="font-medium">{row.label}</span>
          <span class="tabular-nums text-muted-foreground">{row.value == null ? '–' : `${Math.round(row.value)} %`}</span>
        </div>
        <Progress value={row.value ?? 0} class="h-1.5 {tone(row.value)}" />
      </div>
    {/each}
  </div>
{/if}
