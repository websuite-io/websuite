<script lang="ts">
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { FileText, MousePointerClick, RefreshCw, Send } from '@lucide/svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import { loadOrganizationJourney, timeline } from './journey';
  import type { Journey } from './types';

  /**
   * Der Weg einer Organisation (Platz `kampagnen.organization`, seit CRM 0.7): jeder Besuch ihrer
   * Leads auf den eigenen Seiten über die Besucher-Kennung aus dem Plugin, mit den Anfragen
   * dazwischen. Aus Umami, je Lead eine Stunde zwischengespeichert.
   */
  let { organizationId }: { organizationId: string } = $props();

  let journey = $state<Journey | null>(null);
  let failed = $state('');
  let refreshing = $state(false);

  $effect(() => {
    const id = organizationId;
    journey = null;
    failed = '';
    // Nur mit dem Recht „Kampagnen: auswerten“ - sonst nichts zeigen und nichts fragen.
    if (!allowed) return;
    loadOrganizationJourney(id)
      .then((result) => (journey = result))
      .catch((e) => (failed = (e as Error).message));
  });

  async function refresh() {
    refreshing = true;
    try {
      journey = await loadOrganizationJourney(organizationId, true);
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      refreshing = false;
    }
  }

  const time = (iso: string | null) => (iso ? new Date(iso).toLocaleString(language.locale) : '–');
  const clock = (iso: string) => new Date(iso).toLocaleTimeString(language.locale, { hour: '2-digit', minute: '2-digit' });
  let items = $derived(journey ? timeline(journey) : []);
  let allowed = $derived(!!$currentUser?.rights?.includes('kampagnen.analytics'));
</script>

{#if !allowed}
  <!-- Ohne Recht kein Weg - und kein Platzhalter, der nie fertig wird. -->
{:else if failed}
  <p class="text-sm text-destructive">{failed}</p>
{:else if !journey}
  <Skeleton class="h-24 w-full" />
{:else if journey.has_visitor && journey.umami}
  <div class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
    <div class="flex items-center justify-between gap-2">
      <h3 class="flex items-center gap-1 text-sm font-medium">{t('kampagnen.journey.title')}<InfoHint text={t('kampagnen.journey.hint')} /></h3>
      <Hint text={t('kampagnen.journey.refresh')}>
        <Button variant="ghost" size="icon" onclick={refresh} disabled={refreshing} aria-label={t('kampagnen.journey.refresh')}>
          <RefreshCw size={16} class={refreshing ? 'animate-spin' : ''} />
        </Button>
      </Hint>
    </div>
    <div class="space-y-4">
      {#each journey.errors as error (error)}<p class="text-sm text-destructive">{error}</p>{/each}
      {#if !journey.events.length}
        <p class="text-sm text-muted-foreground">{t('kampagnen.journey.empty')}</p>
      {:else}
        <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-sm">
          <dt class="text-muted-foreground">{t('kampagnen.journey.first')}</dt><dd>{time(journey.summary.first_at)}</dd>
          <dt class="text-muted-foreground">{t('kampagnen.journey.last')}</dt><dd>{time(journey.summary.last_at)}</dd>
          <dt class="text-muted-foreground">{t('kampagnen.journey.counts')}</dt>
          <dd>{t('kampagnen.journey.countsValue', { visits: journey.summary.visits, pageviews: journey.summary.pageviews, events: journey.summary.events })}</dd>
          {#if journey.summary.sources.length}
            <dt class="text-muted-foreground">{t('kampagnen.journey.sources')}</dt><dd class="break-words">{journey.summary.sources.join(', ')}</dd>
          {/if}
          {#if journey.summary.campaigns.length}
            <dt class="text-muted-foreground">{t('kampagnen.field.campaign')}</dt><dd class="break-words">{journey.summary.campaigns.join(', ')}</dd>
          {/if}
        </dl>
        <ol class="space-y-3 border-l pl-4">
          {#each items as item, index (index)}
            {#if item.type === 'request'}
              <li class="relative">
                <span class="absolute top-1 -left-[1.4rem] flex size-3 items-center justify-center rounded-full bg-primary"></span>
                <p class="flex items-center gap-1.5 text-sm font-medium">
                  <Send size={14} />{t('kampagnen.journey.request', { form: item.form || '–' })}
                  <span class="font-normal text-muted-foreground">· {time(item.at)}</span>
                </p>
              </li>
            {:else}
              <li class="relative space-y-1">
                <span class="absolute top-1.5 -left-[1.3rem] size-2 rounded-full bg-muted-foreground/50"></span>
                <p class="text-sm">
                  <span class="font-medium">{time(item.at)}</span>
                  <span class="text-muted-foreground"> · {item.site}{item.source ? ` · ${item.source}` : ''}</span>
                </p>
                <ul class="space-y-0.5 text-sm text-muted-foreground">
                  {#each item.steps as step, n (n)}
                    <li class="flex items-center gap-1.5">
                      <span class="w-11 shrink-0 tabular-nums">{clock(step.at)}</span>
                      {#if step.kind === 'event'}
                        <MousePointerClick size={13} class="shrink-0" /><span class="truncate text-foreground">{step.name}</span>
                      {:else}
                        <FileText size={13} class="shrink-0" /><span class="truncate" title={step.path}>{step.path}</span>
                      {/if}
                    </li>
                  {/each}
                </ul>
              </li>
            {/if}
          {/each}
        </ol>
      {/if}
    </div>
  </div>
{/if}
