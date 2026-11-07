<!--
  Ein Auftrag des Installers, Schritt für Schritt.

  Die Schritte kommen vom Server (`installer/runner.py`), mit ihrem Zustand und -
  wenn einer scheitert - der Ausgabe des Befehls. Ein gescheiterter Auftrag ist
  zurückgerollt; das sagt die Meldung darunter ausdrücklich.
-->
<script lang="ts">
  import { Alert, AlertDescription, AlertTitle } from '#core/design/ui/alert/index.ts';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Check, Circle, CircleX, LoaderCircle, MinusCircle } from '@lucide/svelte';
  import type { JobStep, ModuleJob } from '#core/api/modules.ts';
  import { t } from '#core/i18n/i18n.svelte.ts';

  /** `label`: der Anzeigename, wenn die Seite ihn kennt - sonst der Name. */
  let { job, label = '' }: { job: ModuleJob; label?: string } = $props();

  /** Der Name eines Schritts nach seiner Kennung (`modules.job.step.<art>.<schritt>`) - sonst der Text des Servers. */
  function stepLabel(step: JobStep): string {
    const key = `modules.job.step.${job.kind}.${step.key}`;
    const text = t(key);
    return text === key ? step.label : text;
  }

  let finished = $derived(job.steps.filter((s) => s.state === 'done' || s.state === 'skipped').length);
  let percent = $derived(job.status === 'done' ? 100 : Math.round((finished / job.steps.length) * 100));
  let title = $derived(
    t(job.kind === 'install' ? 'modules.job.install' : 'modules.job.uninstall', {
      name: label || job.module || t('modules.job.module')
    })
  );
</script>

<div class="space-y-4 rounded-lg border bg-card p-4">
  <div class="flex items-center justify-between gap-3">
    <p class="font-medium">{title}</p>
    <span class="text-sm text-muted-foreground tabular-nums">{percent} %</span>
  </div>
  <Progress value={percent} max={100} aria-label={title} />

  <ol class="space-y-2 text-sm">
    {#each job.steps as step (step.key)}
      <li class="flex items-start gap-2">
        <span class="mt-0.5">
          {#if step.state === 'done'}
            <Check size={16} class="text-success" />
          {:else if step.state === 'running'}
            <LoaderCircle size={16} class="animate-spin text-info" />
          {:else if step.state === 'failed'}
            <CircleX size={16} class="text-destructive" />
          {:else if step.state === 'skipped'}
            <MinusCircle size={16} class="text-muted-foreground" />
          {:else}
            <Circle size={16} class="text-muted-foreground/50" />
          {/if}
        </span>
        <div class="min-w-0 flex-1">
          <p class={step.state === 'pending' || step.state === 'skipped' ? 'text-muted-foreground' : ''}>
            {stepLabel(step)}
          </p>
          {#if step.detail && step.state !== 'failed'}
            <p class="text-xs text-muted-foreground break-words">{step.detail}</p>
          {/if}
        </div>
      </li>
    {/each}
  </ol>

  {#if job.status === 'failed'}
    <Alert variant="destructive">
      <CircleX />
      <AlertTitle>{t('modules.job.failed.title')}</AlertTitle>
      <AlertDescription>
        <p>{t('modules.job.failed.text')}</p>
        <pre class="mt-2 max-h-48 overflow-auto whitespace-pre-wrap font-mono text-xs">{job.error}</pre>
      </AlertDescription>
    </Alert>
  {:else if job.status === 'restarting'}
    <p class="text-sm text-muted-foreground">{t('modules.job.restarting')}</p>
  {/if}
</div>
