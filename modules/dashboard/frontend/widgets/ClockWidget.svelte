<!-- Uhrzeit und Datum - auf Wunsch mit weiteren Zeitzonen (`timezones`, wie in Glance). -->
<script lang="ts">
  import { onMount } from 'svelte';
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { language } from '#core/i18n/i18n.svelte.ts';
  import { offsetLabel, validZones, zoneLabel, type ClockZone } from '../lib/clock';

  let { size, config }: WidgetProps<{ timezones?: ClockZone[] }> = $props();
  let now = $state(new Date());
  const zones = $derived(validZones(config.timezones));
  const time = (timeZone?: string) => now.toLocaleTimeString(language.locale, { hour: '2-digit', minute: '2-digit', timeZone });

  onMount(() => {
    const timer = setInterval(() => (now = new Date()), 15_000);
    return () => clearInterval(timer);
  });
</script>

<div class="flex h-full flex-col justify-end gap-3">
  <div>
    <p class="font-semibold tracking-tight tabular-nums {size.h >= 3 ? 'text-5xl' : 'text-3xl'}">{time()}</p>
    <p class="text-sm text-muted-foreground">
      {now.toLocaleDateString(language.locale, { weekday: 'long', day: 'numeric', month: 'long' })}
    </p>
  </div>
  {#if zones.length && size.h >= 2}
    <ul class="space-y-1 text-sm">
      {#each zones as zone (zone.timezone)}
        <li class="flex items-baseline gap-2">
          <span class="min-w-0 flex-1 truncate">{zoneLabel(zone)}</span>
          <span class="text-xs text-muted-foreground tabular-nums">{offsetLabel(zone.timezone, now)}</span>
          <span class="font-medium tabular-nums">{time(zone.timezone)}</span>
        </li>
      {/each}
    </ul>
  {/if}
</div>
