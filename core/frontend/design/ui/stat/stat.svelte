<script lang="ts">
  /**
   * Eine Kennzahl: Symbol auf getönter Fläche, große Zahl, Veränderung als Chip, darunter der
   * Zeitraum. Ohne Lesen verständlich, ob es gut läuft (Core 1.3.2, gelernt aus dem Dashboard von
   * „Kaufsignale“). Keine Karte - sie steht in einer Karte, einem Kasten oder einem Widget.
   *
   * Die Farbe des Chips sagt gut oder schlecht, nicht hoch oder runter: bei `better="down"`
   * (Absprünge, offene Tickets) ist weniger grün.
   */
  import type { Component } from 'svelte';
  import { ArrowDownRight, ArrowUpRight, Minus } from '@lucide/svelte';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { cn } from '#core/design/utils.ts';
  import { language } from '#core/i18n/i18n.svelte.ts';
  import { formatDelta, tone, type Better } from './stat';

  interface Props {
    label: string;
    /** Schon formatiert („4,2 Mio. €“, „127“). */
    value: string;
    /** Ein lucide-Symbol - weit typisiert wie in `SideItem`. */
    icon?: Component<any>;
    /** Veränderung in Prozent (`change()`); ohne Angabe kein Chip, `null` heisst „kein Vergleich“. */
    delta?: number | null;
    better?: Better;
    /** Der Zeitraum oder die Bezugsgröße, klein unter der Zahl. */
    caption?: string;
    /** Was der Chip vergleicht („gegenüber den 7 Tagen davor“) - als Tooltip. */
    deltaHint?: string;
    class?: string;
  }

  let { label, value, icon: Icon, delta, better = 'up', caption, deltaHint, class: className }: Props = $props();

  const VARIANT = { good: 'success', bad: 'destructive', neutral: 'secondary' } as const;
  let mood = $derived(tone(delta, better));
  let Arrow = $derived(delta == null || delta === 0 ? Minus : delta > 0 ? ArrowUpRight : ArrowDownRight);
</script>

<div class={cn('flex min-w-0 items-start gap-3', className)}>
  {#if Icon}
    <div class="flex size-9 shrink-0 items-center justify-center rounded-md bg-primary/10 text-primary" aria-hidden="true">
      <Icon size={18} />
    </div>
  {/if}
  <div class="min-w-0 space-y-0.5">
    <div class="truncate text-xs text-muted-foreground">{label}</div>
    <div class="flex flex-wrap items-center gap-2">
      <span class="text-3xl font-semibold tracking-tight tabular-nums">{value}</span>
      {#if delta !== undefined}
        <Hint text={deltaHint ?? ''}>
          <Badge variant={VARIANT[mood]} class="tabular-nums"><Arrow />{formatDelta(delta, language.locale)}</Badge>
        </Hint>
      {/if}
    </div>
    {#if caption}<div class="truncate text-xs text-muted-foreground">{caption}</div>{/if}
  </div>
</div>
