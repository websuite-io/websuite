<script lang="ts">
  import * as Sheet from '#core/design/ui/sheet/index.ts';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Badge } from '#core/design/ui/badge/index.ts';
  import { Switch } from '#core/design/ui/switch/index.ts';
  import { Label } from '#core/design/ui/label/index.ts';
  import { BRAND } from '#core/design/brand/brand.ts';
  import { ExternalLink, Lock, ShieldCheck, Sparkles, Trash2 } from '@lucide/svelte';
  import { STORE_KINDS, type SourcedItem } from '#core/shell/store.ts';
  import ChangeList from '#core/platform/ChangeList.svelte';
  import { t } from '#core/i18n/i18n.svelte.ts';
  import StoreIcon from './StoreIcon.svelte';
  import { TONE, actionLabel, itemLinks, originLabel } from '../lib/look';

  /**
   * Das Detailblatt von der Seite: alles, was man vor dem Installieren wissen
   * will - Beschreibung, Bilder, Version und Änderungen, Rechte, Bedarf.
   */
  interface Props {
    item: SourcedItem | null;
    canManage: boolean;
    canUninstall: boolean;
    canOpen: boolean;
    onclose: () => void;
    onaction: (item: SourcedItem) => void;
    onuninstall: (item: SourcedItem) => void;
    onopenitem: (item: SourcedItem) => void;
    /** Kanal eines installierten Moduls ändern - `null`: wie der Server. */
    onchannel?: (item: SourcedItem, channel: string | null) => void;
    /** Ein Modul, das das Produkt mitbringt, ein- und ausschalten. */
    ontoggle?: (item: SourcedItem, enabled: boolean) => void;
  }
  let { item, canManage, canUninstall, canOpen, onclose, onaction, onuninstall, onopenitem, onchannel, ontoggle }: Props = $props();
  const links = $derived(item ? itemLinks(item) : {});
  const originHref = $derived(links.origin);

  const CHANNEL_LABEL: Record<string, string> = { release: 'Release', beta: 'Beta', alpha: 'Alpha' };

  const PERMISSIONS = ['db', 'media', 'network', 'public', 'settings'];
  const permission = (p: string) => (PERMISSIONS.includes(p) ? t(`store.permission.${p}`) : p);
</script>

<Sheet.Root open={item !== null} onOpenChange={(open) => !open && onclose()}>
  <Sheet.Content side="right" class="gap-0 overflow-y-auto p-0 data-[side=right]:w-full data-[side=right]:sm:max-w-lg">
    {#if item}
      <div
        class="relative border-b p-6 pb-5"
        style="--tone: {TONE[item.kind]}; background: linear-gradient(160deg, color-mix(in srgb, var(--tone) 16%, var(--popover)) 0%, var(--popover) 75%)"
      >
        <div class="flex items-start gap-4 pr-6">
          <StoreIcon {item} size="lg" />
          <div class="min-w-0 space-y-1">
            <div class="flex flex-wrap items-center gap-2">
              <Sheet.Title class="text-xl font-bold tracking-tight">{item.label}</Sheet.Title>
              {#if item.stage === 'beta'}<Badge variant="warning">Beta</Badge>{/if}
              {#if item.stage === 'alpha'}<Badge variant="destructive">Alpha</Badge>{/if}
            </div>
            <Sheet.Description class="text-sm">
              <span class="font-medium" style="color: var(--tone)">{STORE_KINDS[item.kind].label}</span>
              <span class="text-muted-foreground"> · {item.bundled ? originLabel(item) : t('store.community')}</span>
              {#if item.author}<span class="text-muted-foreground"> · {item.author}</span>{/if}
              {#if item.category}<span class="text-muted-foreground"> · {item.category}</span>{/if}
            </Sheet.Description>
          </div>
        </div>

        <div class="mt-5 flex flex-wrap items-center gap-2">
          {#if item.bundled && item.state === 'installed' && canManage && ontoggle}
            <div class="flex items-center gap-2">
              <Switch id="store-toggle" checked={item.enabled !== false} onCheckedChange={(on) => ontoggle(item!, on)} />
              <Label for="store-toggle">{t(item.enabled !== false ? 'store.detail.on' : 'store.detail.off')}</Label>
            </div>
          {:else if item.state === 'blocked'}
            <p class="flex items-center gap-1.5 text-sm text-muted-foreground"><Lock class="size-4" />{item.blocker}</p>
          {:else if canManage && (item.state === 'available' || item.state === 'update')}
            <button
              type="button"
              onclick={() => onaction(item!)}
              class="rounded-full px-5 py-2 text-sm font-semibold text-white shadow-sm transition-transform hover:scale-[1.03]"
              style="background: var(--tone)"
            >
              {item.state === 'update' ? t('store.detail.updateTo', { version: item.version ?? '' }) : actionLabel(item)}
            </button>
          {:else if item.state === 'available'}
            <p class="text-sm text-muted-foreground">{t('store.detail.adminOnly')}</p>
          {/if}
          {#if canOpen && (item.state === 'installed' || item.state === 'update')}
            <Button variant="outline" size="sm" class="rounded-full" onclick={() => onopenitem(item!)}>{t('store.detail.open')}</Button>
          {/if}
          {#if canManage && canUninstall && !item.bundled && item.removable !== false && (item.state === 'installed' || item.state === 'update')}
            <Button variant="ghost" size="sm" class="rounded-full text-muted-foreground" onclick={() => onuninstall(item!)}>
              <Trash2 /> {t('store.detail.remove')}
            </Button>
          {/if}
        </div>
      </div>

      <div class="space-y-6 p-6">
        {#if item.screenshots?.length}
          <div class="-mx-6 flex snap-x gap-3 overflow-x-auto px-6 pb-1">
            {#each item.screenshots as shot (shot)}
              <img src={shot} alt={t('store.detail.screenshot', { name: item.label })} class="h-44 snap-start rounded-xl border object-cover shadow-xs" loading="lazy" />
            {/each}
          </div>
        {/if}

        {#if item.description || item.summary}
          <p class="leading-relaxed whitespace-pre-line">{item.description || item.summary}</p>
        {/if}

        {#if item.news?.length || item.changes}
          <section class="space-y-2 rounded-md border bg-muted/40 p-3">
            <h3 class="flex items-center gap-1.5 text-sm font-medium"><Sparkles class="size-4" />{t('store.news', { version: item.version ?? '' })}</h3>
            {#if item.news?.length}<ChangeList items={item.news} />{/if}
            {#if item.changes}<p class="text-sm whitespace-pre-line text-muted-foreground">{item.changes}</p>{/if}
          </section>
        {/if}

        <dl class="grid grid-cols-[minmax(0,7rem)_minmax(0,1fr)] gap-x-3 gap-y-2.5 text-sm">
          {#if item.version}
            <dt class="text-muted-foreground">{t('store.detail.version')}</dt>
            <dd class="font-mono">{item.version}{#if item.stage === 'beta' || item.stage === 'alpha'}<span class="ml-1 font-sans text-muted-foreground">· {item.stage === 'alpha' ? 'Alpha' : 'Beta'}</span>{/if}{#if item.installedVersion && item.installedVersion !== item.version}<span class="ml-1 font-sans text-muted-foreground">{t('store.detail.installed', { version: item.installedVersion })}</span>{/if}</dd>
          {/if}
          {#if item.testedCore}
            <dt class="text-muted-foreground">{t('store.detail.tested')}</dt>
            <dd>
              Core <span class="font-mono">{item.testedCore}</span>
              {#if item.untested}<Badge variant="warning" class="ml-1">{t('store.detail.untested')}</Badge>{/if}
            </dd>
          {/if}
          <dt class="text-muted-foreground">{t('store.detail.origin')}</dt>
          <dd class="min-w-0">
            {#if originHref}
              <a href={originHref} target="_blank" rel="noreferrer" class="inline-flex max-w-full items-center gap-1 hover:underline"><span class="truncate">{originLabel(item)}</span><ExternalLink class="size-3 shrink-0" /></a>
            {:else}
              {originLabel(item)}
            {/if}
          </dd>
          {#if item.bundled}
            <dt class="text-muted-foreground">{t('store.detail.updates')}</dt>
            <dd>{t('store.detail.bundledUpdates', { brand: BRAND.name })}</dd>
          {/if}
          {#if item.channel && item.kind === 'module' && item.installedVersion && !item.bundled}
            <dt class="text-muted-foreground">{t('store.detail.channel')}</dt>
            <dd>
              {#if canManage && onchannel}
                <select
                  class="h-8 max-w-full rounded-md border border-input bg-background px-2 text-sm"
                  aria-label={t('store.detail.channelOf')}
                  value={item.ownChannel ? item.channel : ''}
                  onchange={(e) => onchannel(item, e.currentTarget.value || null)}
                >
                  <option value="">{t('store.detail.likeServer')}{item.ownChannel ? '' : ` (${CHANNEL_LABEL[item.channel]})`}</option>
                  <option value="release">Release</option>
                  <option value="beta">Beta</option>
                  <option value="alpha">Alpha</option>
                </select>
              {:else}
                {CHANNEL_LABEL[item.channel]}{#if !item.ownChannel}<span class="text-muted-foreground"> · {t('store.detail.likeServerShort')}</span>{/if}
              {/if}
            </dd>
          {/if}
          {#if item.extensions?.length}
            <dt class="text-muted-foreground">{t('store.detail.extensions')}</dt>
            <dd class="flex flex-wrap gap-1">{#each item.extensions as e (e)}<Badge variant="outline">{e}</Badge>{/each}</dd>
          {/if}
          {#if item.requirements?.length}
            <dt class="text-muted-foreground">{t('store.detail.needs')}</dt>
            <dd class="flex flex-wrap gap-1">{#each item.requirements as r (r)}<Badge variant="secondary">{r}</Badge>{/each}</dd>
          {/if}
          {#if links.homepage}
            <dt class="text-muted-foreground">{t('store.detail.homepage')}</dt>
            <dd class="min-w-0"><a href={links.homepage} target="_blank" rel="noreferrer" class="inline-flex max-w-full items-center gap-1 hover:underline"><span class="truncate">{item.homepage?.replace(/^https?:\/\//, '')}</span><ExternalLink class="size-3 shrink-0" /></a></dd>
          {/if}
        </dl>

        {#if item.permissions?.length}
          <section>
            <h3 class="mb-2 flex items-center gap-1.5 text-sm font-semibold"><ShieldCheck class="size-4" />{t('store.detail.permissions')}</h3>
            <ul class="space-y-1 text-sm text-muted-foreground">
              {#each item.permissions as p (p)}<li>· {permission(p)}</li>{/each}
            </ul>
          </section>
        {/if}

        {#if item.removable === false}
          <p class="text-xs text-muted-foreground" title={t('store.detail.fixedHint')}>{t('store.detail.fixed')}</p>
        {/if}
        {#if item.kind !== 'server-app' && !(item.bundled && item.state === 'installed')}
          <p class="text-xs text-muted-foreground">{t('store.detail.restart')}</p>
        {/if}
      </div>
    {/if}
  </Sheet.Content>
</Sheet.Root>
