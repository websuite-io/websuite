<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import type { RuleSeries } from '#modules/scripts/frontend/lib/deliveryRules.ts';

  interface Props {
    series: RuleSeries;
    /** Shown in the tooltip and on the value axis. */
    label: string;
  }

  let { series, label }: Props = $props();

  const W = 320;
  const H = 96;
  const PAD_L = 34;
  const PAD_B = 16;
  const PAD_T = 6;

  let hover = $state<{ x: number; t: number; v: number } | null>(null);

  let bounds = $derived.by(() => {
    const vs = series.points.map((p) => p.v);
    const ts = series.points.map((p) => p.t);
    let min = Math.min(...vs);
    let max = Math.max(...vs);
    // The band has to stay inside the frame or it cannot be read against.
    if (series.band) {
      min = Math.min(min, series.band.from);
      max = Math.max(max, series.band.to);
    }
    if (max - min < 1e-6) {
      min -= 1;
      max += 1;
    }
    const padding = (max - min) * 0.1;
    return { min: min - padding, max: max + padding, t0: Math.min(...ts), t1: Math.max(...ts) };
  });

  const x = (t: number) =>
    PAD_L + ((t - bounds.t0) / Math.max(bounds.t1 - bounds.t0, 1e-6)) * (W - PAD_L - 6);
  const y = (v: number) =>
    PAD_T + (1 - (v - bounds.min) / (bounds.max - bounds.min)) * (H - PAD_T - PAD_B);

  let path = $derived(
    series.points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join(' ')
  );

  function fmtX(t: number): string {
    if (series.xKind === 'run') return `#${Math.round(t)}`;
    const m = Math.floor(t / 60);
    const sec = Math.round(t % 60);
    return `${m}:${sec.toString().padStart(2, '0')}`;
  }

  function onMove(event: PointerEvent) {
    const rect = (event.currentTarget as SVGSVGElement).getBoundingClientRect();
    const px = ((event.clientX - rect.left) / rect.width) * W;
    let nearest = series.points[0];
    for (const p of series.points) {
      if (Math.abs(x(p.t) - px) < Math.abs(x(nearest.t) - px)) nearest = p;
    }
    hover = { x: x(nearest.t), t: nearest.t, v: nearest.v };
  }
</script>

<figure class="space-y-1">
  <svg
    viewBox={`0 0 ${W} ${H}`}
    class="w-full touch-none"
    role="img"
    aria-label={t('scripts.c.chart.overRun', { label })}
    onpointermove={onMove}
    onpointerleave={() => (hover = null)}
  >
    <!-- Target band behind everything, in the muted surface rather than a hue:
         it is context, not a series. -->
    {#if series.band}
      <rect
        x={PAD_L}
        y={y(Math.min(series.band.to, bounds.max))}
        width={W - PAD_L - 6}
        height={Math.max(0, y(Math.max(series.band.from, bounds.min)) - y(Math.min(series.band.to, bounds.max)))}
        class="fill-primary/10"
      />
    {/if}

    <!-- Breathing pauses as spans on the time axis. -->
    {#each series.spans ?? [] as span (span.from)}
      <rect
        x={x(span.from)}
        y={PAD_T}
        width={Math.max(1, x(span.to) - x(span.from))}
        height={H - PAD_T - PAD_B}
        class="fill-muted-foreground/15"
      />
    {/each}

    <line x1={PAD_L} y1={H - PAD_B} x2={W - 6} y2={H - PAD_B} class="stroke-border" stroke-width="1" />

    <path d={path} fill="none" class="stroke-primary" stroke-width="2"
      stroke-linejoin="round" stroke-linecap="round" />

    {#if series.xKind === 'run'}
      {#each series.points as point (point.t)}
        <circle cx={x(point.t)} cy={y(point.v)} r="2.5" class="fill-primary" />
      {/each}
    {/if}

    {#if hover}
      <line x1={hover.x} y1={PAD_T} x2={hover.x} y2={H - PAD_B} class="stroke-border" stroke-width="1" />
      <circle cx={hover.x} cy={y(hover.v)} r="3.5" class="fill-primary stroke-background" stroke-width="2" />
    {/if}

    <text x="2" y={y(bounds.max) + 4} class="fill-muted-foreground text-[9px]">
      {Math.round(bounds.max)}
    </text>
    <text x="2" y={y(bounds.min) + 4} class="fill-muted-foreground text-[9px]">
      {Math.round(bounds.min)}
    </text>
    <text x={PAD_L} y={H - 4} class="fill-muted-foreground text-[9px]">{fmtX(bounds.t0)}</text>
    <text x={W - 6} y={H - 4} text-anchor="end" class="fill-muted-foreground text-[9px]">
      {fmtX(bounds.t1)}
    </text>
  </svg>

  <figcaption class="text-[11px] text-muted-foreground tabular-nums">
    {#if hover}
      {fmtX(hover.t)} · {hover.v.toFixed(hover.v < 10 ? 1 : 0)} {t(series.unit)}
    {:else}
      {t('scripts.c.chart.caption', { what: series.xKind === 'run' ? t(series.points.length === 1 ? 'scripts.c.chart.runs.one' : 'scripts.c.chart.runs.other', { n: series.points.length }) : label, unit: t(series.unit) })}{series.spans?.length ? ` · ${t(series.spans.length === 1 ? 'scripts.c.chart.pauses.one' : 'scripts.c.chart.pauses.other', { n: series.spans.length })}` : ''}
    {/if}
  </figcaption>
</figure>
