<script lang="ts">
  import { RefreshCw } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { healthLook } from '../../lib/health';
  import { checkApp, downloadReport, type AppCheck, type Check, type HealthApp } from '../../lib/healthApi';
  import { checkDot, formatDuration, partDot, partLabel } from '../../lib/serverHealth';

  /**
   * Die Prüfung einer App - erst auf Knopfdruck: je Teil die Prüfungen (grüner oder roter Punkt),
   * die letzten Zeilen Log, dazu Bericht und Prompt für eine KI. Der Prompt wird nur kopiert,
   * nie von selbst an eine KI geschickt. Logs als Text, nie als HTML.
   */
  let { app, open = $bindable(false) }: { app: HealthApp | null; open?: boolean } = $props();

  const LINES = 20;
  let result = $state<AppCheck | null>(null);
  let error = $state('');
  let loading = $state(false);
  let downloading = $state(false);
  let loadedFor = '';

  async function run() {
    if (!app) return;
    loading = true;
    error = '';
    try {
      result = await checkApp(app.id, LINES);
    } catch (e) {
      result = null;
      error = e instanceof Error ? e.message : String(e);
    } finally {
      loading = false;
    }
  }

  $effect(() => {
    if (open && app && loadedFor !== app.id) {
      loadedFor = app.id;
      result = null;
      void run();
    }
    if (!open) loadedFor = '';
  });

  async function download() {
    if (!app) return;
    downloading = true;
    try {
      await downloadReport(app.id, LINES);
      toast.success(t('libreworkspace.gesundheit.reportSaved'));
    } catch (e) {
      toast.error(t('libreworkspace.gesundheit.reportFailed'), { description: e instanceof Error ? e.message : String(e) });
    } finally {
      downloading = false;
    }
  }

  async function copyPrompt() {
    if (!result) return;
    try {
      await navigator.clipboard.writeText(result.prompt);
      toast.success(t('libreworkspace.gesundheit.promptCopied'));
    } catch {
      toast.error(t('libreworkspace.gesundheit.promptFailed'));
    }
  }

  const REACH = new Set(['certificate', 'timeout', 'dns', 'refused', 'unreachable']);

  function label(check: Check): string {
    return t(`libreworkspace.gesundheit.checks.${check.id}`);
  }

  function detail(check: Check): string {
    if (check.id === 'reachable' && REACH.has(check.detail)) return t(`libreworkspace.gesundheit.reach.${check.detail}`);
    return check.detail;
  }

  function status(check: Check): string {
    return check.ok === true
      ? t('libreworkspace.gesundheit.checkOk')
      : check.ok === false
        ? t('libreworkspace.gesundheit.checkBad')
        : t('libreworkspace.gesundheit.checkInfo');
  }
</script>

{#snippet checkList(checks: Check[])}
  <ul class="space-y-1.5 text-sm">
    {#each checks as check, index (`${check.id}:${index}`)}
      <li class="flex items-start gap-2">
        <Hint text={status(check)}>
          <span class="mt-1.5 size-2 shrink-0 rounded-full {checkDot(check)}" role="img" aria-label={status(check)}></span>
        </Hint>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-baseline justify-between gap-x-3">
            <span>{label(check)}</span>
            <span class="min-w-0 truncate text-xs text-muted-foreground tabular-nums">{check.value || '–'}</span>
          </div>
          {#if detail(check)}
            <p class="text-xs break-words whitespace-pre-wrap text-muted-foreground">{detail(check)}</p>
          {/if}
        </div>
      </li>
    {/each}
  </ul>
{/snippet}

<Sheet.Root bind:open>
  <!-- Kein Fokus auf das erste Element: sonst stuende gleich der Tooltip des ⓘ offen. -->
  <Sheet.Content
    side="right"
    class="gap-0 data-[side=right]:w-full data-[side=right]:sm:max-w-2xl"
    onOpenAutoFocus={(event) => event.preventDefault()}
  >
    <Sheet.Header class="border-b">
      <Sheet.Title class="flex items-center gap-2 pr-8">
        {#if app}
          {@const look = healthLook(result?.app.health ?? app.health)}
          <!-- Ohne Tooltip: der Dialog fokussiert sonst als Erstes den Punkt und zeigt ihn gleich. -->
          <span class="size-2 shrink-0 rounded-full {look.dot}" role="img" aria-label={t(look.label)}></span>
        {/if}
        <span class="truncate">{t('libreworkspace.gesundheit.checkTitle', { name: app?.name ?? '' })}</span>
      </Sheet.Title>
      <Sheet.Description class="flex items-center gap-1.5">
        {result ? t('libreworkspace.gesundheit.checkedAt', { time: new Date(result.checked_at).toLocaleString() }) : t('libreworkspace.gesundheit.checking')}
        <InfoHint text={t('libreworkspace.gesundheit.redactedHint')} />
      </Sheet.Description>
    </Sheet.Header>

    <div class="min-h-0 flex-1 space-y-6 overflow-y-auto p-4">
      {#if loading && !result}
        <div class="space-y-3">
          <Skeleton class="h-4 w-1/2" />
          <Skeleton class="h-24 w-full" />
          <Skeleton class="h-40 w-full" />
        </div>
      {:else if error}
        <div class="rounded-lg border border-dashed bg-card p-6 text-center text-sm text-muted-foreground">{error}</div>
      {:else if result}
        <section class="space-y-2">
          <h3 class="text-sm font-medium">{t('libreworkspace.gesundheit.appChecks')}</h3>
          {@render checkList(result.checks)}
        </section>
        {#each result.parts as part (part.name)}
          <section class="space-y-3">
            <h3 class="flex items-center gap-2 text-sm font-medium">
              <Hint text={t(partLabel(part.state))}>
                <span class="size-2 shrink-0 rounded-full {partDot(part.state)}" role="img" aria-label={t(partLabel(part.state))}></span>
              </Hint>
              <span class="truncate font-mono text-xs">{part.name}</span>
              <span class="text-xs font-normal text-muted-foreground">
                {part.kind === 'container' ? t('libreworkspace.gesundheit.container') : t('libreworkspace.gesundheit.unit')}
              </span>
            </h3>
            {@render checkList(part.checks)}
            <div class="space-y-1.5">
              <p class="text-xs text-muted-foreground">
                {part.logs.length
                  ? t('libreworkspace.gesundheit.logLines', { count: part.logs.length })
                  : part.logs_read ? t('libreworkspace.gesundheit.logEmpty') : t('libreworkspace.gesundheit.logUnread')}
              </p>
              {#if part.logs.length}
                <pre class="max-h-64 overflow-auto rounded-md border bg-muted/40 p-3 font-mono text-[11px] leading-relaxed whitespace-pre">{part.logs.join('\n')}</pre>
              {/if}
            </div>
          </section>
        {:else}
          <p class="text-sm text-muted-foreground">{t('libreworkspace.gesundheit.noParts')}</p>
        {/each}
        {#if result.outages.length}
          <section class="space-y-2">
            <h3 class="text-sm font-medium">{t('libreworkspace.gesundheit.recentOutages')}</h3>
            <ul class="space-y-1 text-sm">
              {#each result.outages.slice(0, 5) as outage (outage.id)}
                <li class="flex flex-wrap justify-between gap-x-3">
                  <span class="truncate">{outage.part || t('libreworkspace.gesundheit.wholeApp')}</span>
                  <span class="text-xs text-muted-foreground tabular-nums">
                    {new Date(outage.started_at).toLocaleString()} · {outage.open ? t('libreworkspace.gesundheit.ongoing') : formatDuration(outage.duration_seconds)}
                  </span>
                </li>
              {/each}
            </ul>
          </section>
        {/if}
      {/if}
    </div>

    <Sheet.Footer class="flex-row flex-wrap justify-end gap-2 border-t">
      <Hint text={t('libreworkspace.gesundheit.checkAgain')}>
        <Button variant="ghost" size="icon" onclick={run} disabled={loading} aria-label={t('libreworkspace.gesundheit.checkAgain')}>
          <RefreshCw class={loading ? 'animate-spin' : ''} />
        </Button>
      </Hint>
      <Button variant="outline" onclick={copyPrompt} disabled={!result}>{t('libreworkspace.gesundheit.copyPrompt')}</Button>
      <Button onclick={download} disabled={!result || downloading}>{t('libreworkspace.gesundheit.download')}</Button>
    </Sheet.Footer>
  </Sheet.Content>
</Sheet.Root>
