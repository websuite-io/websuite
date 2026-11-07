<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import { toast } from 'svelte-sonner';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import SettingsSection from '#core/platform/SettingsSection.svelte';
  import ChangeList from '#core/platform/ChangeList.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import { loadUpdates, startUpdates, type UpdatesState } from '../lib/api';

  /**
   * Updates der Module unter Einstellungen → Updates (Platz `updates.packages`). Eingespielt wird
   * nacheinander - der Server arbeitet die Warteschlange ab (`backend/updates.py`); solange etwas
   * läuft oder wartet, fragt die Seite alle fünf Sekunden nach.
   */
  /** `embedded`: im Kasten von Einstellungen → Über, ohne eigenen Abschnitt - nur Überschrift und Liste. */
  let { embedded = false }: { embedded?: boolean } = $props();

  let data = $state<UpdatesState | null>(null);
  let busy = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;

  const active = $derived(Boolean(data && (data.busy || data.queue.length)));

  async function refresh() {
    try {
      data = await loadUpdates();
    } catch {
      // Während des Neustarts antwortet der Server kurz nicht - weiter fragen.
    }
    clearTimeout(timer);
    if (active) timer = setTimeout(refresh, 5000);
  }

  onMount(refresh);
  onDestroy(() => clearTimeout(timer));

  async function start(keys: string[] | 'all') {
    busy = true;
    try {
      data = await startUpdates(keys);
      toast.success(t('store.updates.started'));
      await refresh();
    } catch (e) {
      toast.error(t(e instanceof Error ? e.message : String(e)));
    } finally {
      busy = false;
    }
  }
</script>

{#snippet content()}
  {#if !data}
    <Skeleton class="h-16 w-full" />
  {:else if data.error}
    <p class="text-sm text-destructive">{data.error}</p>
  {:else}
    <div class="space-y-4">
      {#if data.updates.length}
        <ul class="divide-y rounded-md border">
          {#each data.updates as update (update.key)}
            {@const queued = data.queue.includes(update.key)}
            <li class="flex flex-wrap items-center gap-3 p-3">
              <div class="min-w-40 flex-1">
                <p class="text-sm font-medium">{update.label}</p>
                <p class="text-xs text-muted-foreground">
                  <span class="font-mono">{update.installed}</span> → <span class="font-mono">{update.version}</span>
                  {#if update.channel !== 'release'}· {t('store.updates.channel', { channel: update.channel })}{/if}
                </p>
              </div>
              {#if update.stage !== 'release'}
                <Badge variant={update.stage === 'alpha' ? 'destructive' : 'warning'}>{update.stage === 'alpha' ? 'Alpha' : 'Beta'}</Badge>
              {/if}
              {#if update.untested}<Badge variant="warning">{t('store.updates.untested')}</Badge>{/if}
              {#if queued}
                <span class="text-xs text-muted-foreground">{t('store.updates.queued')}</span>
              {:else}
                <Button variant="outline" size="sm" disabled={busy} onclick={() => start([update.key])}>{t('store.updates.one')}</Button>
              {/if}
              {#if update.news?.length}
                <!-- Was das Update bringt - vor dem Klick, nicht erst im Fenster „Neu in …“ danach. -->
                <div class="basis-full"><ChangeList items={update.news} /></div>
              {/if}
            </li>
          {/each}
        </ul>
        {#if data.updates.length > 1}
          <Button variant="outline" disabled={busy || active} onclick={() => start('all')}>{t('store.updates.all')}</Button>
        {/if}
      {:else}
        <p class="text-sm text-muted-foreground">{t('store.updates.none')}</p>
      {/if}
      {#if active}<p class="text-xs text-muted-foreground">{t('store.updates.busy')}</p>{/if}
      {#if data.last}
        <p class="text-xs text-muted-foreground">{t('store.updates.last', { key: data.last.key, result: data.last.result })}</p>
      {/if}
    </div>
  {/if}
{/snippet}

{#if embedded}
  <div class="space-y-2">
    <h3 class="text-sm font-medium">{t('store.updates.title')}</h3>
    {@render content()}
  </div>
{:else}
  <SettingsSection title={t('store.updates.title')} description={t('store.updates.description')}>
    {@render content()}
  </SettingsSection>
{/if}
