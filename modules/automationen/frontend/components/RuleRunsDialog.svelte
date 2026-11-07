<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import { Dialog, DialogContent, DialogHeader, DialogTitle } from '#core/design/ui/dialog/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { loadRuleRuns, type RuleRun } from '../lib/rules';

  /** Die letzten Läufe einer Regel - Stand als Punkt, Ergebnis oder Fehler, Inhalt aufklappbar. */
  let { open = $bindable(false), ruleId, title }: { open?: boolean; ruleId: number | null; title: string } = $props();

  let runs = $state<RuleRun[] | null>(null);
  let error = $state('');

  $effect(() => {
    if (!open || ruleId === null) return;
    runs = null;
    error = '';
    loadRuleRuns(ruleId)
      .then((data) => (runs = data.runs))
      .catch((e) => (error = (e as Error).message));
  });

  const when = (value: string | null) => (value ? new Date(value).toLocaleString(language.locale) : '');
  const dot = (state: RuleRun['state']) =>
    state === 'done' ? 'bg-success' : state === 'failed' ? 'bg-destructive' : 'bg-warning';
</script>

<Dialog bind:open>
  <DialogContent class="sm:max-w-xl">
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
          <li class="space-y-2 p-3 text-sm">
            <div class="flex min-w-0 items-center gap-2">
              <Hint text={t(`automationen.rules.run.${run.state}`)}>
                <span class="inline-block size-2 shrink-0 rounded-full {dot(run.state)}" role="img" aria-label={t(`automationen.rules.run.${run.state}`)}></span>
              </Hint>
              <span class="shrink-0">{when(run.created_at)}</span>
              <span class={run.error ? 'truncate text-destructive' : 'truncate text-muted-foreground'}>{run.error || run.result}</span>
            </div>
            <details>
              <summary class="cursor-pointer text-xs text-muted-foreground">JSON</summary>
              <pre class="mt-2 overflow-x-auto rounded-md border bg-muted/40 p-3 font-mono text-xs">{JSON.stringify(run.payload, null, 2)}</pre>
            </details>
          </li>
        {/each}
      </ul>
    {/if}
  </DialogContent>
</Dialog>
