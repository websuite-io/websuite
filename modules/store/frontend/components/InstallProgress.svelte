<script lang="ts">
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { Check, ChevronDown, LoaderCircle, X } from '@lucide/svelte';
  import type { StoreItem, StoreTaskState } from '#core/shell/store.ts';
  import ProgressBar from './ProgressBar.svelte';
  import StoreIcon from './StoreIcon.svelte';

  /**
   * Eine laufende Installation oben im Store: Symbol und Name, die drei Stufen
   * (Warteschlange → Installation → Fertig), der Balken, der Schritt, der gerade
   * läuft, und auf Wunsch das Protokoll.
   */
  interface Props {
    item: StoreItem;
    action: 'install' | 'uninstall';
    task: StoreTaskState;
    ondismiss: () => void;
  }

  let { item, action, task, ondismiss }: Props = $props();
  let showLog = $state(false);

  const STAGES = $derived([
    { id: 'queued', label: t('store.stage.queued') },
    { id: 'running', label: t(action === 'install' ? 'store.stage.install' : 'store.stage.remove') },
    { id: 'done', label: t(task.status === 'failed' ? 'store.stage.failed' : 'store.stage.done') }
  ]);
  const reached = $derived(task.status === 'queued' ? 0 : task.status === 'running' ? 1 : 2);
  const finished = $derived(task.status === 'done' || task.status === 'failed');
  const tail = $derived((task.log ?? '').split('\n').slice(-40).join('\n'));
</script>

<li class="space-y-3 rounded-lg border bg-card p-4">
  <div class="flex items-center gap-3">
    <StoreIcon {item} size="sm" />
    <div class="min-w-0 flex-1">
      <p class="truncate font-medium">{item.label}</p>
      <p class="truncate text-xs text-muted-foreground" title={task.step}>
        {#if task.status === 'queued' && task.stalled}<span class="text-warning-subtle-foreground">{t('store.progress.stalled')}</span>
        {:else if task.status === 'queued'}{t('store.task.waiting')}
        {:else if task.status === 'done'}{t(action === 'install' ? 'store.task.doneInstall' : 'store.task.doneRemove')}
        {:else}{task.step || t(action === 'install' ? 'store.task.runningInstall' : 'store.task.runningRemove')}{/if}
      </p>
    </div>
    {#if finished}
      <button
        type="button"
        class="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground"
        aria-label={t('store.hide')}
        onclick={ondismiss}
      >
        <X class="size-4" />
      </button>
    {/if}
  </div>

  <!-- Die drei Stufen -->
  <ol class="flex items-center gap-2 text-xs" aria-label={t('store.progress.steps')}>
    {#each STAGES as stage, i (stage.id)}
      {@const done = i < reached || (i === 2 && task.status === 'done')}
      {@const current = i === reached && !done}
      <li class="flex items-center gap-1.5 {done || current ? 'text-foreground' : 'text-muted-foreground'}">
        <span
          class="flex size-5 items-center justify-center rounded-full border text-[0.65rem] font-semibold
            {done ? 'border-success bg-success text-white' : ''}
            {current && task.status === 'failed' ? 'border-destructive bg-destructive text-white' : ''}
            {current && task.status !== 'failed' ? 'border-primary text-primary' : ''}"
        >
          {#if done}<Check class="size-3" />
          {:else if current && task.status === 'failed'}<X class="size-3" />
          {:else if current}<LoaderCircle class="size-3 animate-spin" />
          {:else}{i + 1}{/if}
        </span>
        {stage.label}
      </li>
      {#if i < STAGES.length - 1}<span class="h-px flex-1 bg-border"></span>{/if}
    {/each}
  </ol>

  <ProgressBar status={task.status} />

  {#if task.log}
    <div>
      <button
        type="button"
        class="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
        aria-expanded={showLog}
        onclick={() => (showLog = !showLog)}
      >
        <ChevronDown class="size-3.5 transition-transform {showLog ? 'rotate-180' : ''}" />{t('store.task.log')}
      </button>
      {#if showLog}
        <pre class="mt-2 max-h-56 overflow-auto rounded-md border bg-muted/40 p-2 font-mono text-[11px] leading-[18px] whitespace-pre-wrap text-muted-foreground">{tail}</pre>
      {/if}
    </div>
  {/if}
</li>
