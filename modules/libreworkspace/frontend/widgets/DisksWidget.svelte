<!-- Platten des Servers (Server 0.1.5): SMART, RAID und LVM - warnt, wenn eine Platte auffällig wird. Alle 5 Minuten neu, nur Administratoren. -->
<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { loadSystemData, type SystemData } from '../lib/healthApi';
  import { diskDot, diskLabel, hasStorage, storageProblems, worstStorage } from '../lib/systemHealth';

  let { report, size }: WidgetProps = $props();
  let data = $state<SystemData | null>(null);
  let error = $state('');

  const problems = $derived(data ? storageProblems(data) : []);
  const count = $derived(data ? data.smart.disks.length + data.raid.arrays.length + data.lvm.volumes.length : 0);

  async function refresh() {
    try {
      data = await loadSystemData();
      error = '';
      const worst = worstStorage(data);
      const failed = problems.filter((p) => p.state === 'failed').length;
      report(
        !hasStorage(data)
          ? { tone: 'neutral', label: t('libreworkspace.widget.disks.none') }
          : worst === 'failed'
            ? { tone: 'error', label: t('libreworkspace.widget.disks.failed', { count: failed }) }
            : worst === 'warning'
              ? { tone: 'warning', label: t('libreworkspace.widget.disks.warning', { count: problems.length }) }
              : { tone: 'ok', label: t('libreworkspace.widget.disks.ok') }
      );
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('libreworkspace.ws.widget.noValues') });
    }
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 300_000);
    return () => clearInterval(timer);
  });

  const problemText = (p: { detail: string; problems: Record<string, number> }) =>
    Object.entries(p.problems).map(([k, v]) => `${t(`libreworkspace.gesundheit.smart.${k}`)}: ${v}`).join(', ') || p.detail;
</script>

{#if error}
  <p class="text-sm text-muted-foreground">{error}</p>
{:else if !data}
  <p class="text-sm text-muted-foreground">{t('libreworkspace.ui.laedt2')}</p>
{:else if !hasStorage(data)}
  <p class="text-sm text-muted-foreground">{t('libreworkspace.widget.disks.none')}</p>
{:else}
  <a href="/libreworkspace/gesundheit" class="flex h-full flex-col gap-2 rounded-md text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none">
    {#if !problems.length}
      <p class="flex items-center gap-2">
        <span class="size-2 shrink-0 rounded-full {diskDot('ok')}" aria-hidden="true"></span>
        <span class="font-medium">{t('libreworkspace.widget.disks.ok')}</span>
      </p>
      <p class="text-muted-foreground">{t('libreworkspace.widget.disks.count', { count })}</p>
    {:else}
      <ul class="space-y-1.5">
        {#each problems.slice(0, size.h >= 2 ? 5 : 2) as problem (problem.name)}
          <li class="min-w-0">
            <div class="flex items-center gap-2">
              <Hint text={t(diskLabel(problem.state))}>
                <span class="size-2 shrink-0 rounded-full {diskDot(problem.state)}" role="img" aria-label={t(diskLabel(problem.state))}></span>
              </Hint>
              <span class="truncate font-medium">{problem.name}</span>
            </div>
            <p class="truncate pl-4 text-xs text-muted-foreground">{problemText(problem)}</p>
          </li>
        {/each}
      </ul>
    {/if}
  </a>
{/if}
