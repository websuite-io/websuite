<script lang="ts">
  import { Clock, Play } from '@lucide/svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import type { ModuleSchedule } from '#core/api/modules.ts';

  /**
   * Eine Aufgabe nach Zeitplan in Einstellungen → Module: wie oft, der letzte Lauf als
   * Punkt (Text im Tooltip) und „Jetzt ausführen“. Gestartet wird sie sonst vom Dienst
   * `run_schedules` - auch ohne dass jemand die App offen hat.
   */
  let {
    schedule,
    disabled = false,
    onrun
  }: { schedule: ModuleSchedule; disabled?: boolean; onrun: () => void } = $props();

  let label = $derived(t(schedule.label));

  function interval(minutes: number): string {
    if (!minutes) return t('modules.schedule.manual');
    const count =
      minutes % 1440 === 0
        ? t('modules.schedule.days', { count: minutes / 1440 })
        : minutes % 60 === 0
          ? t('modules.schedule.hours', { count: minutes / 60 })
          : t('modules.schedule.minutes', { count: minutes });
    return t('modules.schedule.every', { interval: count });
  }

  const time = (iso?: string) => (iso ? new Date(iso).toLocaleString(language.locale) : '');

  let status = $derived(
    schedule.state === 'running'
      ? t('modules.schedule.running', { time: time(schedule.started_at) })
      : schedule.state === 'failed'
        ? t('modules.schedule.failed', { time: time(schedule.finished_at || schedule.started_at), error: schedule.error ?? '' })
        : schedule.state === 'done'
          ? [t('modules.schedule.done', { time: time(schedule.finished_at) }), schedule.result].filter(Boolean).join(' ')
          : t('modules.schedule.never')
  );
  let color = $derived(
    schedule.state === 'running'
      ? 'bg-primary animate-pulse'
      : schedule.state === 'failed'
        ? 'bg-destructive'
        : schedule.state === 'done'
          ? 'bg-success'
          : 'bg-muted-foreground/40'
  );
</script>

<li class="flex items-center gap-2 text-sm">
  <Clock class="size-3.5 shrink-0 text-muted-foreground" />
  <span class="min-w-0 flex-1 truncate">
    {label}
    <span class="text-xs text-muted-foreground"> · {interval(schedule.every_minutes)}</span>
  </span>
  <Hint text={status}>
    <span class="inline-block size-2 shrink-0 rounded-full {color}" role="img" aria-label={status}></span>
  </Hint>
  <Hint text={t('modules.schedule.run', { name: label })}>
    <Button
      variant="ghost"
      size="icon-sm"
      aria-label={t('modules.schedule.run', { name: label })}
      disabled={disabled || schedule.state === 'running'}
      onclick={onrun}
    >
      <Play />
    </Button>
  </Hint>
</li>
