<script lang="ts">
  import { onMount } from 'svelte';
  import { ChevronRight } from '@lucide/svelte';
  import * as Collapsible from '#core/design/ui/collapsible/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import Hint from '#core/design/Hint.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { toolState, type ToolInfo, type ToolStatus } from '../chatText';

  /**
   * Ein Werkzeugaufruf im Verlauf (KI 0.4): eine kleine Zeile mit Status-Punkt, aufklappbar mit
   * Argumenten und Antwort (gekürzt, als Text - nie HTML, keine Bilder, keine Links). Wartet ein
   * änderndes Werkzeug, steht statt der Zeile die Bestätigung da: Werkzeug, Verbindung, Werte und
   * „Ausführen“/„Abbrechen“. Was dann läuft, entscheidet der Server - hier wird nur gefragt.
   */
  let {
    tool,
    busy = false,
    onconfirm
  }: {
    tool: ToolInfo;
    busy?: boolean;
    onconfirm?: (action: 'run' | 'cancel') => void;
  } = $props();

  let now = $state(Date.now());
  onMount(() => {
    const timer = setInterval(() => (now = Date.now()), 15_000);
    return () => clearInterval(timer);
  });

  // Ohne Knopf (eine ältere Antwort - eine neue Frage hat sie abgelöst) wartet nichts mehr.
  const shown = $derived.by(() => {
    const found = toolState(tool, now);
    return found === 'pending' && !onconfirm ? 'expired' : found;
  });
  const DOT: Record<ToolStatus, string> = {
    running: 'bg-muted-foreground animate-pulse',
    pending: 'bg-warning',
    ok: 'bg-success',
    error: 'bg-destructive',
    cancelled: 'bg-muted-foreground/50',
    expired: 'bg-muted-foreground/50'
  };
  const LABEL: Record<ToolStatus, string> = {
    running: 'ki.tools.status.running',
    pending: 'ki.tools.status.pending',
    ok: 'ki.tools.status.ok',
    error: 'ki.tools.status.error',
    cancelled: 'ki.tools.status.cancelled',
    expired: 'ki.tools.status.expired'
  };
  const name = $derived(tool.title || tool.tool);
</script>

{#if shown === 'pending' && onconfirm}
  <div class="space-y-3 rounded-md border bg-muted/40 p-3" role="group" aria-label={t('ki.tools.confirm.label')}>
    <div class="flex min-w-0 items-center gap-2">
      <Hint text={t('ki.tools.status.pending')}>
        <span class="inline-block size-2 shrink-0 rounded-full {DOT.pending}" role="img" aria-label={t('ki.tools.status.pending')}></span>
      </Hint>
      <p class="min-w-0 truncate text-sm font-medium">{t('ki.tools.confirm.title', { tool: name })}</p>
    </div>
    <p class="text-xs text-muted-foreground">{tool.connection} · {tool.tool}</p>
    {#if tool.arguments && tool.arguments !== '{}'}
      <pre class="max-h-48 overflow-auto rounded-md border bg-background p-2 font-mono text-xs whitespace-pre-wrap break-words">{tool.arguments}</pre>
    {/if}
    <div class="flex flex-wrap gap-2">
      <Button size="sm" disabled={busy} onclick={() => onconfirm('run')}>{t('ki.tools.confirm.run')}</Button>
      <Button size="sm" variant="outline" disabled={busy} onclick={() => onconfirm('cancel')}>{t('ki.tools.confirm.cancel')}</Button>
    </div>
  </div>
{:else}
  <Collapsible.Root class="rounded-md border bg-muted/40">
    <Collapsible.Trigger class="group flex w-full min-w-0 items-center gap-2 px-3 py-1.5 text-left text-xs text-muted-foreground hover:text-foreground">
      <Hint text={t(LABEL[shown])}>
        <span class="inline-block size-2 shrink-0 rounded-full {DOT[shown]}" role="img" aria-label={t(LABEL[shown])}></span>
      </Hint>
      <span class="min-w-0 flex-1 truncate"><span class="font-medium text-foreground">{name}</span> · {tool.connection}</span>
      <ChevronRight class="size-3.5 shrink-0 transition-transform group-data-[state=open]:rotate-90" />
    </Collapsible.Trigger>
    <Collapsible.Content class="space-y-2 px-3 pb-3">
      {#if tool.arguments && tool.arguments !== '{}'}
        <div class="space-y-1.5">
          <p class="text-xs font-medium text-muted-foreground">{t('ki.tools.arguments')}</p>
          <pre class="max-h-40 overflow-auto rounded-md border bg-background p-2 font-mono text-xs whitespace-pre-wrap break-words">{tool.arguments}</pre>
        </div>
      {/if}
      {#if tool.result}
        <div class="space-y-1.5">
          <p class="text-xs font-medium text-muted-foreground">{shown === 'error' ? t('ki.tools.error') : t('ki.tools.result')}</p>
          <pre class="max-h-60 overflow-auto rounded-md border bg-background p-2 font-mono text-xs whitespace-pre-wrap break-words">{tool.result}</pre>
        </div>
      {:else}
        <p class="text-xs text-muted-foreground">{t(LABEL[shown])}</p>
      {/if}
    </Collapsible.Content>
  </Collapsible.Root>
{/if}
