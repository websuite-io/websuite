<!--
  Neuigkeiten: die neuesten Einträge aller Feeds - Titel als Link (neuer Tab, `safeWebUrl`),
  darunter klein Quelle und Alter. Der Server liest die Feeds (`/api/dashboard/web/rss`, 15 min
  zwischengespeichert); hier alle 15 Minuten neu.
-->
<script lang="ts">
  import type { WidgetProps } from '#core/shell/widgets.ts';
  import { WidgetNotice } from '#modules/dashboard/public/index.ts';
  import { language, t } from '#core/i18n/i18n.svelte.ts';
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { ScrollArea } from '#core/design/ui/scroll-area/index.ts';
  import { Pencil, Plus } from '@lucide/svelte';
  import SitesDialog from './SitesDialog.svelte';
  import { ago, loadFeeds, normalizeSites, type FeedItem, type Site } from './web';

  const MAX = 10;
  let { config, setConfig, report, editing }: WidgetProps<{ feeds?: Site[]; limit?: number }> = $props();
  const feeds = $derived(normalizeSites(config.feeds, MAX));
  let items = $state<FeedItem[] | null>(null);
  let error = $state('');
  let now = $state(new Date());
  let open = $state(false);

  async function refresh(list: Site[], limit: number) {
    if (!list.length) return report(null);
    try {
      const body = await loadFeeds(list, limit);
      items = body.items;
      error = '';
      now = new Date();
      const failed = body.feeds.filter((f) => !f.ok);
      report(failed.length ? { tone: 'warning', label: failed.map((f) => f.error).join(' · ') || t('dashboard.web.rss.feedsFailed', { count: failed.length }) } : null);
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
      report({ tone: 'error', label: t('dashboard.web.rss.failed') });
    }
  }

  $effect(() => {
    const list = feeds;
    const limit = Math.max(1, Math.min(50, Number(config.limit) || 10));
    void refresh(list, limit);
    const timer = setInterval(() => refresh(list, limit), 15 * 60_000);
    return () => clearInterval(timer);
  });
</script>

<div class="group/rss relative h-full">
  {#if feeds.length === 0}
    <button
      type="button"
      class="flex h-full w-full items-center justify-center gap-2 rounded-md border border-dashed bg-card text-sm text-muted-foreground hover:text-foreground"
      onclick={() => (open = true)}
    >
      <Plus class="size-4" />{t('dashboard.web.rss.empty')}
    </button>
  {:else}
    {#if error}
      <WidgetNotice kind="error" text={t('dashboard.web.rss.failed')} detail={error} />
    {:else if !items}
      <WidgetNotice kind="loading" text={t('dashboard.web.loading')} />
    {:else if items.length === 0}
      <WidgetNotice kind="empty" text={t('dashboard.web.rss.none')} />
    {:else}
      <ScrollArea class="h-full">
        <ul class="space-y-2 pr-8 {editing ? 'pointer-events-none' : ''}">
          {#each items as item, i (i)}
            {@const href = safeWebUrl(item.link)}
            <li class="min-w-0">
              {#if href}
                <a {href} target="_blank" rel="noopener noreferrer" class="line-clamp-2 text-sm hover:underline">{item.title}</a>
              {:else}
                <span class="line-clamp-2 text-sm">{item.title}</span>
              {/if}
              <span class="flex gap-1.5 text-xs text-muted-foreground">
                <span class="truncate">{item.source}</span>
                {#if item.date}<span aria-hidden="true">·</span><span class="shrink-0">{ago(item.date, now, language.locale)}</span>{/if}
              </span>
            </li>
          {/each}
        </ul>
      </ScrollArea>
    {/if}
    <div class="absolute top-0 right-0 opacity-0 transition-opacity group-hover/rss:opacity-100 focus-within:opacity-100 {editing ? 'opacity-100' : ''}">
      <Hint text={t('dashboard.web.rss.edit')}>
        <Button variant="ghost" size="icon-xs" aria-label={t('dashboard.web.rss.edit')} onclick={() => (open = true)}><Pencil /></Button>
      </Hint>
    </div>
  {/if}
</div>

<SitesDialog bind:open title={t('dashboard.web.rss.title')} items={feeds} limit={MAX} onsave={(next) => setConfig({ feeds: next })} />
