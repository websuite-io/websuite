<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import Contributions from '#core/shell/Contributions.svelte';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import type { SystemData } from '../../lib/healthApi';
  import { formatBytes } from '../../lib/serverHealth';
  import { diskDot, diskLabel } from '../../lib/systemHealth';

  /** Platten (Server 0.1.5): SMART je Platte, RAID, LVM - nur lesend; eingreifen in Cockpit. */
  let { data }: { data: SystemData } = $props();

  const problem = (key: string) => t(`libreworkspace.gesundheit.smart.${key}`);
</script>

<section class="space-y-3">
  <div class="flex flex-wrap items-center justify-between gap-2">
    <h2 class="flex items-center gap-1.5 text-lg font-semibold tracking-tight">
      {t('libreworkspace.gesundheit.disks')}
      <InfoHint text={t('libreworkspace.gesundheit.disksHint')} />
    </h2>
    <Contributions name="libreworkspace.health.cockpit" props={{ area: 'storage' }} />
  </div>
  <ul class="divide-y rounded-lg border bg-card">
    {#if !data.smart.available}
      <li class="flex items-center gap-1.5 px-4 py-3 text-sm text-muted-foreground">
        {t('libreworkspace.gesundheit.smart.unavailable')}
        <InfoHint text={t('libreworkspace.gesundheit.smart.unavailableHint')} />
      </li>
    {/if}
    {#each data.smart.disks as disk (disk.device)}
      <li class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
        <span class="flex min-w-0 flex-1 items-center gap-2">
          <Hint text={t(diskLabel(disk.state))}>
            <span class="size-2 shrink-0 rounded-full {diskDot(disk.state)}" role="img" aria-label={t(diskLabel(disk.state))}></span>
          </Hint>
          <span class="font-medium">{disk.device}</span>
          <span class="truncate text-muted-foreground">{disk.model}</span>
        </span>
        <span class="flex flex-wrap gap-x-4 text-xs text-muted-foreground tabular-nums">
          {#if disk.capacity_bytes}<span>{formatBytes(disk.capacity_bytes)}</span>{/if}
          {#if disk.temperature != null}<span>{disk.temperature} °C</span>{/if}
          {#if disk.power_on_hours != null}<span>{t('libreworkspace.gesundheit.smart.hours', { hours: disk.power_on_hours.toLocaleString(language.locale) })}</span>{/if}
          {#if disk.wear_percent != null}<span>{t('libreworkspace.gesundheit.smart.wear', { percent: disk.wear_percent })}</span>{/if}
          {#each Object.entries(disk.problems) as [key, count] (key)}
            <span class="text-warning">{problem(key)}: {count}</span>
          {/each}
        </span>
      </li>
    {/each}
    {#each data.raid.arrays as array (array.name)}
      <li class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
        <span class="flex min-w-0 flex-1 items-center gap-2">
          <Hint text={t(diskLabel(array.health))}>
            <span class="size-2 shrink-0 rounded-full {diskDot(array.health)}" role="img" aria-label={t(diskLabel(array.health))}></span>
          </Hint>
          <span class="font-medium">{array.name}</span>
          <span class="truncate text-muted-foreground">RAID {array.level.replace('raid', '')} · {array.devices.join(', ')}</span>
        </span>
        <span class="text-xs text-muted-foreground tabular-nums">[{array.status}]{array.sync ? ` · ${array.sync}` : ''}</span>
      </li>
    {/each}
    {#each data.lvm.volumes as volume (`${volume.group}/${volume.name}`)}
      <li class="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
        <span class="flex min-w-0 flex-1 items-center gap-2">
          <Hint text={t(diskLabel(volume.health))}>
            <span class="size-2 shrink-0 rounded-full {diskDot(volume.health)}" role="img" aria-label={t(diskLabel(volume.health))}></span>
          </Hint>
          <span class="font-medium">{volume.group}/{volume.name}</span>
          <span class="text-muted-foreground">LVM</span>
        </span>
        <span class="text-xs text-muted-foreground tabular-nums">
          {volume.size_bytes ? formatBytes(volume.size_bytes) : ''}{volume.data_percent != null ? ` · ${volume.data_percent} %` : ''}
        </span>
      </li>
    {/each}
  </ul>
</section>
