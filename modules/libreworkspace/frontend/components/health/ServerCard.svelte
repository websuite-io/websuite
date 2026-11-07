<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import type { HealthSettings, ServerValues } from '../../lib/healthApi';
  import { formatBytes, formatDuration, formatMb, loadTone, TONE_BAR, TONE_DOT, usageTone, type Tone } from '../../lib/serverHealth';

  /** Wie es dem Server geht: RAM, Swap, Platten mit Balken, Last, Laufzeit, Neustart nötig. */
  let { server, settings }: { server: ServerValues; settings: HealthSettings } = $props();

  const tone = (percent: number | null | undefined) => usageTone(percent, settings.warn, settings.critical);
  const toneLabel: Record<Tone, string> = {
    ok: 'libreworkspace.gesundheit.tone.ok',
    warn: 'libreworkspace.gesundheit.tone.warn',
    critical: 'libreworkspace.gesundheit.tone.critical',
    none: 'libreworkspace.health.unknown'
  };

  type Row = { key: string; label: string; percent: number | null; text: string };
  const rows = $derived<Row[]>([
    ...(server.ram
      ? [{ key: 'ram', label: t('libreworkspace.gesundheit.ram'), percent: server.ram.percent,
           text: t('libreworkspace.gesundheit.usedOf', { used: formatMb(server.ram.used_mb), total: formatMb(server.ram.total_mb) }) }]
      : []),
    ...(server.swap && server.swap.total_mb
      ? [{ key: 'swap', label: t('libreworkspace.gesundheit.swap'), percent: server.swap.percent,
           text: t('libreworkspace.gesundheit.usedOf', { used: formatMb(server.swap.used_mb), total: formatMb(server.swap.total_mb) }) }]
      : []),
    ...server.disks.map((d) => ({
      key: `disk:${d.mountpoint}`,
      label: d.mountpoint,
      percent: d.percent,
      text: t('libreworkspace.gesundheit.freeOf', { free: formatBytes(d.free_bytes), total: formatBytes(d.total_bytes) })
    }))
  ]);
  const loadState = $derived(server.load ? loadTone(server.load.five, server.load.cores) : 'none');
</script>

<div class="rounded-lg border bg-card p-4 sm:p-5">
  <div class="grid gap-x-8 gap-y-4 md:grid-cols-2">
    <div class="space-y-3">
      {#each rows as row (row.key)}
        {@const state = tone(row.percent)}
        <div class="space-y-1.5">
          <div class="flex items-baseline justify-between gap-2 text-sm">
            <span class="flex min-w-0 items-center gap-2">
              <Hint text={t(toneLabel[state])}>
                <span class="size-2 shrink-0 rounded-full {TONE_DOT[state]}" role="img" aria-label={t(toneLabel[state])}></span>
              </Hint>
              <span class="truncate font-medium">{row.label}</span>
            </span>
            <span class="shrink-0 text-xs text-muted-foreground tabular-nums">{row.text} · {Math.round(row.percent ?? 0)} %</span>
          </div>
          <Progress value={row.percent ?? 0} class="h-1.5 {TONE_BAR[state]}" />
        </div>
      {/each}
    </div>
    <dl class="grid grid-cols-2 content-start gap-3 text-sm">
      <div class="rounded-md border bg-muted/40 p-3">
        <dt class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.load')}</dt>
        <dd class="mt-1 flex items-center gap-2 font-medium tabular-nums">
          {#if server.load}
            <Hint text={t('libreworkspace.gesundheit.loadHint', { cores: server.load.cores })}>
              <span class="size-2 shrink-0 rounded-full {TONE_DOT[loadState]}" role="img" aria-label={t(toneLabel[loadState])}></span>
            </Hint>
            {server.load.one.toFixed(2)} · {server.load.five.toFixed(2)} · {server.load.fifteen.toFixed(2)}
          {:else}–{/if}
        </dd>
      </div>
      <div class="rounded-md border bg-muted/40 p-3">
        <dt class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.cores')}</dt>
        <dd class="mt-1 font-medium tabular-nums">{server.load?.cores ?? '–'}</dd>
      </div>
      <div class="rounded-md border bg-muted/40 p-3">
        <dt class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.uptime')}</dt>
        <dd class="mt-1 font-medium tabular-nums">{formatDuration(server.uptime_seconds)}</dd>
      </div>
      <div class="rounded-md border bg-muted/40 p-3">
        <dt class="text-xs text-muted-foreground">{t('libreworkspace.gesundheit.reboot')}</dt>
        <dd class="mt-1 flex items-center gap-2 font-medium">
          {#if server.reboot.required}
            <Hint text={server.reboot.packages.join(', ') || t('libreworkspace.gesundheit.rebootNeeded')}>
              <span class="size-2 shrink-0 rounded-full bg-warning" role="img" aria-label={t('libreworkspace.gesundheit.rebootNeeded')}></span>
            </Hint>
            {t('libreworkspace.gesundheit.rebootNeeded')}
          {:else}
            <span class="size-2 shrink-0 rounded-full bg-success" aria-hidden="true"></span>
            {t('libreworkspace.gesundheit.rebootNo')}
          {/if}
        </dd>
        {#if server.updates}
          <dd class="mt-0.5 text-xs text-muted-foreground">{t('libreworkspace.gesundheit.updates', { count: server.updates })}</dd>
        {/if}
      </div>
    </dl>
  </div>
</div>
