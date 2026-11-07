<!--
  Kalender: der Monat, Montag zuerst, heute hervorgehoben. Mit einem Kalender aus Nextcloud
  (Einstellung „Termine aus“) trägt ein Tag mit Terminen einen Punkt; ab halber Breite stehen die
  Termine des gewählten Tags daneben, sonst darunter, wenn Platz ist. Ohne Kalender nur der Monat.
  Fehlt die Verbindung, die Freigabe oder der Kalender, steht dort `WidgetNotice` (Dashboard 1.0).
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { currentUser } from '#core/auth/auth.ts';
  import { CONNECTIONS_HREF, WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { ChevronLeft, ChevronRight } from '@lucide/svelte';
  import { calendarProblem, dayKey, eventsByDay, loadEvents, monthGrid, monthKey, type CalendarConfig, type CalendarEvent } from './month';

  let { config, size, report }: WidgetProps<Partial<CalendarConfig>> = $props();

  let today = $state(new Date());
  let shown = $state(new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  let selected = $state(dayKey(new Date()));
  let events = $state<CalendarEvent[]>([]);
  /** Was fehlt (Verbindung, Freigabe, Kalender) oder schiefging - Dashboard 1.0, `WidgetNotice`. */
  let problem = $state<(ReturnType<typeof calendarProblem> & { detail: string }) | null>(null);

  const source = $derived(config.calendar && config.calendar !== 'none' ? config.calendar : '');
  const weeks = $derived(monthGrid(shown.getFullYear(), shown.getMonth()));
  const byDay = $derived(eventsByDay(events));
  const title = $derived(new Intl.DateTimeFormat(language.locale, { month: 'long', year: 'numeric' }).format(shown));
  const weekdays = $derived(
    weeks[0].map((d) => new Intl.DateTimeFormat(language.locale, { weekday: 'narrow' }).format(d))
  );
  const dayEvents = $derived(byDay.get(selected) ?? []);
  const time = (iso: string) => new Intl.DateTimeFormat(language.locale, { hour: '2-digit', minute: '2-digit' }).format(new Date(iso));
  const selectedLabel = $derived(
    new Intl.DateTimeFormat(language.locale, { weekday: 'long', day: 'numeric', month: 'long' }).format(
      new Date(Number(selected.slice(0, 4)), Number(selected.slice(5, 7)) - 1, Number(selected.slice(8, 10)))
    )
  );

  function step(months: number) {
    shown = new Date(shown.getFullYear(), shown.getMonth() + months, 1);
  }

  function goToday() {
    today = new Date();
    shown = new Date(today.getFullYear(), today.getMonth(), 1);
    selected = dayKey(today);
  }

  $effect(() => {
    const month = monthKey(shown);
    if (!source) {
      events = [];
      problem = null;
      report(null);
      return;
    }
    let alive = true;
    loadEvents(source, month)
      .then((body) => {
        if (!alive) return;
        events = body.events;
        problem = null;
        report(null);
      })
      .catch((e) => {
        if (!alive) return;
        events = [];
        problem = { ...calendarProblem(e), detail: e instanceof Error ? e.message : String(e) };
        report({ tone: problem.kind === 'setup' ? 'warning' : 'error', label: t(problem.text) });
      });
    return () => (alive = false);
  });

  $effect(() => {
    // Um Mitternacht weiter - ein Dashboard bleibt oft tagelang offen.
    const timer = setInterval(() => (today = new Date()), 60_000);
    return () => clearInterval(timer);
  });
</script>

{#snippet list()}
  <div class="flex min-h-0 flex-1 flex-col gap-1.5">
    <p class="text-xs font-medium text-muted-foreground">{selectedLabel}</p>
    {#if problem}
      <WidgetNotice
        kind={problem.kind}
        text={t(problem.text)}
        detail={problem.detail}
        action={problem.connections && $currentUser?.is_staff ? { label: t('dashboard.calendar.connections'), href: CONNECTIONS_HREF } : undefined}
      />
    {:else if dayEvents.length === 0}
      <p class="text-xs text-muted-foreground">{t('dashboard.calendar.noEvents')}</p>
    {:else}
      <ScrollArea class="min-h-0 flex-1">
        <ul class="space-y-1 pr-2">
          {#each dayEvents as event, i (i)}
            <li class="flex gap-2 text-sm">
              <span class="w-12 shrink-0 text-xs leading-5 text-muted-foreground tabular-nums">
                {event.allDay ? t('dashboard.calendar.allDay') : time(event.start)}
              </span>
              <span class="min-w-0 truncate">{event.title}</span>
            </li>
          {/each}
        </ul>
      </ScrollArea>
    {/if}
  </div>
{/snippet}

<!-- Nebeneinander erst, wenn die Karte wirklich breit ist (Container, nicht Raster - auf dem Handy
     ist auch ein breites Widget schmal); sonst die Termine darunter, so weit Platz ist. -->
<div class="@container h-full">
<div class="flex h-full flex-col gap-3 @lg:flex-row @lg:gap-4">
  <div class="flex shrink-0 flex-col gap-1.5 @lg:w-1/2">
    <div class="flex items-center gap-1">
      <button type="button" class="min-w-0 flex-1 truncate text-left text-sm font-medium capitalize" onclick={goToday}>{title}</button>
      <Hint text={t('dashboard.calendar.previous')}>
        <Button variant="ghost" size="icon-xs" aria-label={t('dashboard.calendar.previous')} onclick={() => step(-1)}><ChevronLeft /></Button>
      </Hint>
      <Hint text={t('dashboard.calendar.next')}>
        <Button variant="ghost" size="icon-xs" aria-label={t('dashboard.calendar.next')} onclick={() => step(1)}><ChevronRight /></Button>
      </Hint>
    </div>
    <div class="grid grid-cols-7 gap-y-0.5 text-center text-xs">
      {#each weekdays as name, i (i)}
        <span class="pb-1 text-muted-foreground">{name}</span>
      {/each}
      {#each weeks as week, w (w)}
        {#each week as day (dayKey(day))}
          {@const key = dayKey(day)}
          {@const isToday = key === dayKey(today)}
          {@const outside = day.getMonth() !== shown.getMonth()}
          {@const busy = byDay.has(key)}
          <button
            type="button"
            class="relative mx-auto flex size-7 items-center justify-center rounded-full tabular-nums
              {isToday ? 'bg-primary font-semibold text-primary-foreground' : key === selected && source ? 'bg-accent' : 'hover:bg-accent'}
              {outside && !isToday ? 'text-muted-foreground' : ''}"
            aria-current={isToday ? 'date' : undefined}
            aria-pressed={key === selected}
            onclick={() => (selected = key)}
          >
            {day.getDate()}
            {#if busy}
              <span class="absolute bottom-0.5 size-1 rounded-full {isToday ? 'bg-primary-foreground' : 'bg-primary'}" aria-hidden="true"></span>
            {/if}
          </button>
        {/each}
      {/each}
    </div>
  </div>
  {#if source && (size.h >= 4 || size.w >= 6)}
    {@render list()}
  {/if}
</div>
</div>
