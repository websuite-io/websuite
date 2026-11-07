<script lang="ts">
  import { onMount } from 'svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Progress } from '#core/design/ui/progress/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { STATE_DOT, ago, bufferPercent, formatSize, loadForwarding, type Forwarding } from './forwarding';

  /**
   * Weitergabe der Protokolle an einen anderen Server (Platz `libreworkspace.health.security` der
   * Seite Gesundheit, nur Administratoren): Ziel, letzte Übergabe, was wartet, Puffer auf der
   * Platte - und rot, wenn sie hängt. Alle 60 Sekunden neu. Einrichten nur auf dem Server.
   */
  let data = $state<Forwarding | null>(null);
  let error = $state('');
  let now = $state(Date.now());

  async function refresh() {
    try {
      data = await loadForwarding();
      error = '';
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
    now = Date.now();
  }

  onMount(() => {
    void refresh();
    const timer = setInterval(refresh, 60_000);
    return () => clearInterval(timer);
  });

  const current = $derived(data?.evaluation.state ?? 'unknown');
  const fwd = $derived(data?.forwarding ?? null);
  const percent = $derived(bufferPercent(fwd));
</script>

<div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
  <div class="flex items-center justify-between gap-2">
    <h3 class="flex items-center gap-1.5 text-sm font-medium">
      {t('libreworkspace.protokoll.forwarding.title')}
      <InfoHint text={t('libreworkspace.protokoll.forwarding.hint')} />
    </h3>
    {#if data}
      <Hint text={t(`libreworkspace.protokoll.forwarding.state.${current}`)}>
        <span class="size-2.5 shrink-0 rounded-full {STATE_DOT[current]}" role="img" aria-label={t(`libreworkspace.protokoll.forwarding.state.${current}`)}></span>
      </Hint>
    {/if}
  </div>

  {#if error}
    <p class="text-sm text-muted-foreground">{error}</p>
  {:else if !data}
    <Skeleton class="h-16 w-full" />
  {:else if data.error}
    <p class="text-sm text-muted-foreground">{data.error}</p>
  {:else if !fwd?.configured}
    <div class="flex items-center gap-1.5 text-sm text-muted-foreground">
      {t('libreworkspace.protokoll.forwarding.off')}
      <InfoHint text={t('libreworkspace.protokoll.forwarding.setupHint')} />
    </div>
  {:else}
    {#if current === 'stuck'}
      <ul class="space-y-1 text-sm text-destructive">
        {#each data.evaluation.reasons as reason (reason)}
          <li>{t(`libreworkspace.protokoll.forwarding.reason.${reason}`, { minutes: data.settings.stuck_minutes })}</li>
        {/each}
      </ul>
    {/if}
    <dl class="grid grid-cols-1 gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
      <div class="flex justify-between gap-2 sm:block">
        <dt class="text-muted-foreground">{t('libreworkspace.protokoll.forwarding.target')}</dt>
        <dd class="truncate font-mono text-xs sm:mt-0.5">{fwd.target}</dd>
      </div>
      <div class="flex justify-between gap-2 sm:block">
        <dt class="text-muted-foreground">{t('libreworkspace.protokoll.forwarding.lastSuccess')}</dt>
        <dd class="tabular-nums sm:mt-0.5">{ago(fwd.last_success, now, language.locale)}</dd>
      </div>
      <div class="flex justify-between gap-2 sm:block">
        <dt class="text-muted-foreground">{t('libreworkspace.protokoll.forwarding.queue')}</dt>
        <dd class="tabular-nums sm:mt-0.5">{(fwd.queue ?? 0).toLocaleString(language.locale)}</dd>
      </div>
      <div class="flex justify-between gap-2 sm:block">
        <dt class="text-muted-foreground">{t('libreworkspace.protokoll.forwarding.buffer')}</dt>
        <dd class="tabular-nums sm:mt-0.5">
          {formatSize(fwd.disk_bytes, language.locale)}{#if fwd.max_disk_bytes}{` / ${formatSize(fwd.max_disk_bytes, language.locale)}`}{/if}
        </dd>
      </div>
    </dl>
    {#if percent != null && percent > 0}
      <Progress value={percent} class="h-1.5 {percent >= 80 ? '[&>*]:bg-destructive' : '[&>*]:bg-warning'}" aria-label={t('libreworkspace.protokoll.forwarding.buffer')} />
    {/if}
  {/if}
</div>
