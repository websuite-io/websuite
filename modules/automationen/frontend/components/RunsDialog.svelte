<script lang="ts">
  import { ExternalLink } from '@lucide/svelte';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadRuns, type AutomationRun } from '../lib/api';

  /** Die letzten Läufe einer Automation aus dem Programm - Stand als Punkt, Link zum Lauf dort. */
  let {
    open = $bindable(false),
    automationId,
    title,
    provider
  }: { open?: boolean; automationId: number | null; title: string; provider: string } = $props();

  let runs = $state<AutomationRun[] | null>(null);
  let error = $state('');

  $effect(() => {
    if (!open || automationId === null) return;
    runs = null;
    error = '';
    loadRuns(automationId)
      .then((data) => {
        runs = data.runs;
        error = data.error;
      })
      .catch((e) => (error = (e as Error).message));
  });

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');

  function duration(run: AutomationRun) {
    if (!run.started_at || !run.stopped_at) return '';
    const seconds = (new Date(run.stopped_at).getTime() - new Date(run.started_at).getTime()) / 1000;
    const number = (value: number, digits: number) =>
      value.toLocaleString(language.locale, { minimumFractionDigits: digits, maximumFractionDigits: digits });
    return seconds < 60 ? `${number(seconds, 1)} s` : `${number(seconds / 60, 0)} min`;
  }

  const dot = (status: AutomationRun['status']) =>
    status === 'success' ? 'bg-success' : status === 'error' ? 'bg-destructive' : 'bg-warning';
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-lg">
    <DialogHeader>
      <DialogTitle>{t('automationen.runs')} · {title}</DialogTitle>
    </DialogHeader>
    {#if error}
      <p class="text-sm text-destructive">{error}</p>
    {:else if !runs}
      <Skeleton class="h-24 w-full" />
    {:else if !runs.length}
      <p class="rounded-md border border-dashed bg-card p-3 text-sm text-muted-foreground">{t('automationen.runs.empty')}</p>
    {:else}
      <ul class="max-h-[60vh] divide-y overflow-y-auto rounded-md border">
        {#each runs as run (run.id)}
          <li class="flex items-center justify-between gap-2 p-3 text-sm">
            <div class="flex min-w-0 items-center gap-2">
              <Hint text={t(`automationen.run.${run.status}`)}>
                <span class="inline-block size-2 shrink-0 rounded-full {dot(run.status)}" role="img" aria-label={t(`automationen.run.${run.status}`)}></span>
              </Hint>
              <span class="truncate">{when(run.started_at)}</span>
              <span class="shrink-0 text-xs text-muted-foreground">{duration(run)}</span>
            </div>
            <Hint text={t('automationen.runs.open', { provider })}>
              <Button variant="ghost" size="icon" href={run.url} target="_blank" rel="noopener noreferrer" aria-label={t('automationen.runs.open', { provider })}>
                <ExternalLink size={16} />
              </Button>
            </Hint>
          </li>
        {/each}
      </ul>
    {/if}
  </DialogContent>
</Dialog>
