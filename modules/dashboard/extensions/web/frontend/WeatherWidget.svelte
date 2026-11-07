<!--
  Wetter: jetzt (Symbol, Temperatur, Art), der Ort mit Tiefst- und Höchstwert, darunter die
  nächsten Stunden als Balken - die laufende hervorgehoben. Die Daten holt der Server von
  Open-Meteo (`/api/dashboard/web/weather`, 15 min zwischengespeichert); hier alle 15 Minuten neu.
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { Input } from '#core/design/ui/input/index.ts';
  import { Cloud, CloudDrizzle, CloudFog, CloudLightning, CloudRain, CloudSnow, CloudSun, Moon, Sun } from '@lucide/svelte';
  import { barHeight, loadWeather, weatherKind, type Weather, type WeatherKind } from './web';

  let { config, setConfig, size, report }: WidgetProps<{ location?: string; units?: string }> = $props();
  let weather = $state<Weather | null>(null);
  let error = $state('');
  let draft = $state('');

  const ICONS: Record<WeatherKind, typeof Sun> = {
    clear: Sun, cloudy: CloudSun, overcast: Cloud, fog: CloudFog, drizzle: CloudDrizzle, rain: CloudRain, snow: CloudSnow, storm: CloudLightning
  };
  const place = $derived(typeof config.location === 'string' ? config.location.trim() : '');
  const fahrenheit = $derived(config.units === 'imperial');
  const kind = $derived(weatherKind(weather?.current.code));
  const Now = $derived(kind === 'clear' && weather && !weather.current.day ? Moon : ICONS[kind]);
  /** So viele Stunden, wie Balken in die Breite passen. */
  const hours = $derived((weather?.hours ?? []).slice(0, size.w >= 9 ? 24 : size.w >= 6 ? 12 : 6));
  const range = $derived.by(() => {
    const values = hours.map((h) => h.temperature).filter((v): v is number => v != null);
    return { min: Math.min(...values), max: Math.max(...values) };
  });
  const round = (v: number | null | undefined) => (v == null ? '–' : Math.round(v));
  const hourLabel = (iso: string) => new Intl.DateTimeFormat(language.locale, { hour: 'numeric' }).format(new Date(iso));

  async function refresh(where: string, imperial: boolean) {
    if (!where) return report(null);
    try {
      weather = await loadWeather(where, imperial);
      error = '';
      report(null);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.web.weather.failed') });
    }
  }

  $effect(() => {
    const where = place;
    const imperial = fahrenheit;
    weather = null;
    void refresh(where, imperial);
    const timer = setInterval(() => refresh(where, imperial), 15 * 60_000);
    return () => clearInterval(timer);
  });

  function choose(event: SubmitEvent) {
    event.preventDefault();
    if (draft.trim()) setConfig({ location: draft.trim() });
  }
</script>

{#if !place}
  <form class="flex h-full items-center" onsubmit={choose}>
    <Input bind:value={draft} placeholder={t('dashboard.web.weather.placePlaceholder')} aria-label={t('dashboard.web.weather.place')} class="h-8 text-sm" />
  </form>
{:else if error}
  <WidgetNotice kind="error" text={t('dashboard.web.weather.failed')} detail={error} />
{:else if !weather}
  <WidgetNotice kind="loading" text={t('dashboard.web.loading')} />
{:else}
  <div class="flex h-full flex-col justify-between gap-3">
    <div class="flex items-center gap-3">
      <Now class="size-9 shrink-0 text-muted-foreground" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <p class="text-3xl font-semibold tracking-tight tabular-nums">{round(weather.current.temperature)}°</p>
        <p class="truncate text-xs text-muted-foreground">{t(`dashboard.web.weather.kind.${kind}`)}</p>
      </div>
      <div class="min-w-0 text-right">
        <p class="truncate text-sm font-medium">{weather.place.name}</p>
        <p class="text-xs text-muted-foreground tabular-nums">
          {t('dashboard.web.weather.minMax', { min: round(weather.today.min), max: round(weather.today.max) })}
        </p>
      </div>
    </div>
    {#if hours.length && size.h >= 2}
      <div class="flex min-h-0 flex-1 items-end gap-1">
        {#each hours as hour, i (hour.time)}
          {@const label = t('dashboard.web.weather.hour', { time: hourLabel(hour.time), temperature: round(hour.temperature) })}
          <div class="flex h-full max-h-28 min-w-0 flex-1 flex-col items-center gap-1" title={label} aria-label={label}>
            <div class="flex min-h-6 w-full flex-1 items-end">
              <div class="w-full rounded-sm {i === 0 ? 'bg-primary' : 'bg-primary/25'}" style="height: {barHeight(hour.temperature, range.min, range.max)}%"></div>
            </div>
            <span class="text-[0.625rem] text-muted-foreground tabular-nums {i % 2 && hours.length > 12 ? 'invisible' : ''}">{hourLabel(hour.time).replace(/\s?Uhr$/, '')}</span>
          </div>
        {/each}
      </div>
    {/if}
  </div>
{/if}
