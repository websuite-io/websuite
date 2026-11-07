<script lang="ts">
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { onMount } from 'svelte';
  import { page } from '$app/state';
  import { goto } from '$app/navigation';
  import { requireUser } from '#core/auth/auth.ts';
  import { confirmAction } from '#core/shell/confirmDialog.svelte.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import Hint from '#core/design/Hint.svelte';
  import InfoHint from '#core/design/InfoHint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { Skeleton } from '#core/design/ui/skeleton/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { toast } from 'svelte-sonner';
  import { ArrowLeft, ExternalLink, Pencil, RefreshCw, Trash2 } from '@lucide/svelte';
  import SiteSheet from '../components/SiteSheet.svelte';
  import StatusDot from '../components/StatusDot.svelte';
  import VisitorsSection from '../components/VisitorsSection.svelte';
  import { currentUser } from '#core/auth/auth.ts';
  import PluginInstall from '../components/PluginInstall.svelte';
  import { checkNow, deleteSite, loadChecks, loadSite, updateSite } from '../lib/api';
  import { CERT_WARN_DAYS, certDays, statusColor, statusLabelKey } from '../lib/status';
  import type { Site, SiteCheck, UpdateEntry } from '../types';

  /** Eine Seite: Erreichbarkeit mit Verlauf, Zertifikat, WordPress mit offenen Updates. */

  let id = $derived(page.params.id ?? '');
  let site = $state<Site | null>(null);
  let checks = $state<SiteCheck[]>([]);
  let loading = $state(true);
  let editing = $state(false);
  let checking = $state(false);

  onMount(async () => {
    await requireUser();
  });

  $effect(() => {
    if (id) void load(id);
  });

  async function load(siteId: string) {
    loading = true;
    try {
      [site, checks] = await Promise.all([loadSite(siteId), loadChecks(siteId)]);
    } catch (e) {
      toast.error(t('webseiten.notLoaded', { error: (e as Error).message }));
    } finally {
      loading = false;
    }
  }

  async function check() {
    checking = true;
    try {
      const result = await checkNow(id);
      await load(id);
      if (result.wordpress_error) toast.warning(result.wordpress_error);
      else toast.success(t('webseiten.checked', { status: t(statusLabelKey(result.status)) }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      checking = false;
    }
  }

  async function save(patch: Partial<Site>) {
    await updateSite(id, patch);
    toast.success(t('webseiten.saved'));
    await load(id);
  }

  async function remove() {
    if (!site) return;
    const ok = await confirmAction({
      title: t('webseiten.delete.title'),
      description: t('webseiten.delete.description', { name: site.name }),
      confirmLabel: t('common.delete'),
      destructive: true
    });
    if (!ok) return;
    await deleteSite(id);
    toast.success(t('webseiten.deleted'));
    goto('/webseiten');
  }

  const time = (iso: string | null) => (iso ? new Date(iso).toLocaleString(language.locale) : '–');
  const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(language.locale) : '–');

  /** Verlauf von links (alt) nach rechts (neu). */
  let history = $derived([...checks].reverse());
  let days = $derived(site ? certDays(site) : null);
  let groups = $derived(
    site
      ? ([
          ['core', 'webseiten.updates.core'],
          ['plugins', 'webseiten.updates.plugins'],
          ['themes', 'webseiten.updates.themes']
        ] as const)
          .map(([key, label]) => ({ key, label, items: (site?.updates[key] ?? []) as UpdateEntry[] }))
          .filter((g) => g.items.length)
      : []
  );
</script>

<PageShell>
  {#if loading && !site}
    <div class="space-y-3"><Skeleton class="h-8 w-64" /><Skeleton class="h-40 w-full" /></div>
  {:else if !site}
    <p class="text-muted-foreground">{t('webseiten.notFound')} <a href="/webseiten">{t('webseiten.toList')}</a></p>
  {:else}
    <div class="space-y-8">
      <div class="flex flex-wrap items-start justify-between gap-3">
        <div class="min-w-0">
          <a href="/webseiten" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            <ArrowLeft size={14} />{t('webseiten.title')}
          </a>
          <h1 class="flex items-center gap-2 text-2xl font-bold tracking-tight"><StatusDot {site} />{site.name}</h1>
          <a href={safeWebUrl(site.url)} target="_blank" rel="noopener noreferrer" class="inline-flex items-center gap-1 text-sm text-muted-foreground hover:underline">
            {site.url}<ExternalLink size={12} />
          </a>
        </div>
        <div class="flex flex-wrap gap-2">
          <Button onclick={check} disabled={checking}><RefreshCw size={16} class="mr-1 {checking ? 'animate-spin' : ''}" />{t('webseiten.checkNow')}</Button>
          <Hint text={t('webseiten.edit')}>
            <Button variant="ghost" size="icon" onclick={() => (editing = true)} aria-label={t('webseiten.edit')}><Pencil size={16} /></Button>
          </Hint>
          <Hint text={t('common.delete')}>
            <Button variant="ghost" size="icon" onclick={remove} aria-label={t('common.delete')}><Trash2 size={16} /></Button>
          </Hint>
        </div>
      </div>

      <div class="grid gap-6 lg:grid-cols-2">
        <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-sm font-medium">{t('webseiten.reachability')}</h2>
          <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
            <dt class="text-muted-foreground">{t('webseiten.field.status')}</dt>
            <dd>{t(statusLabelKey(site.status))}{site.status_detail ? ` · ${site.status_detail}` : ''}</dd>
            {#if site.problem_since}
              <dt class="text-muted-foreground">{t('webseiten.field.problemSince')}</dt>
              <dd>{time(site.problem_since)}</dd>
            {/if}
            <dt class="text-muted-foreground">{t('webseiten.field.response')}</dt>
            <dd class="tabular-nums">{site.response_ms != null ? `${site.response_ms} ms` : '–'}{site.http_status ? ` · HTTP ${site.http_status}` : ''}</dd>
            <dt class="text-muted-foreground">{t('webseiten.field.cert')}</dt>
            <dd class={days !== null && days < CERT_WARN_DAYS ? 'font-medium text-destructive' : ''}>
              {#if days === null}–{:else}{date(site.cert_expires_at)} · {days < 0 ? t('webseiten.cert.expired') : t('webseiten.cert.days', { count: days })}{/if}
              {#if site.cert_issuer}<span class="text-muted-foreground"> · {site.cert_issuer}</span>{/if}
            </dd>
            <dt class="text-muted-foreground">{t('webseiten.field.checked')}</dt>
            <dd>{time(site.checked_at)}</dd>
          </dl>
          {#if history.length}
            <div class="space-y-1.5">
              <p class="flex items-center gap-1 text-xs text-muted-foreground">{t('webseiten.history')}<InfoHint text={t('webseiten.historyHint')} /></p>
              <div class="flex h-6 items-end gap-px" role="img" aria-label={t('webseiten.history')}>
                {#each history as entry (entry.id)}
                  <span
                    class="h-full min-w-0 flex-1 rounded-[1px] {statusColor(entry.status)}"
                    title="{time(entry.created_at)} · {t(statusLabelKey(entry.status))}{entry.response_ms != null ? ` · ${entry.response_ms} ms` : ''}"
                  ></span>
                {/each}
              </div>
            </div>
          {/if}
        </section>

        {#if !site.connection_id}
          <section class="space-y-4 rounded-lg border border-dashed bg-card p-4 sm:p-5">
            <h2 class="flex items-center gap-1 text-sm font-medium">{t('webseiten.wordpress.title')}<InfoHint text={t('webseiten.wordpress.setupHint')} /></h2>
            <PluginInstall url={site.url} always />
            <div class="flex flex-wrap gap-2">
              <Button variant="outline" onclick={() => (editing = true)}>{t('webseiten.wordpress.connect')}</Button>
            </div>
          </section>
        {:else}
          <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
            <h2 class="text-sm font-medium">{t('webseiten.wordpress.title')}</h2>
            {#if site.wordpress_error}
              <p class="text-sm text-destructive">{site.wordpress_error}</p>
              <!-- Fehlt das Plugin, gleich der Weg dorthin. -->
              <PluginInstall url={site.url} connected />
            {/if}
            <dl class="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
              <dt class="text-muted-foreground">WordPress</dt>
              <dd>{site.wp_version || '–'}</dd>
              <dt class="text-muted-foreground">PHP</dt>
              <dd>{site.php_version || '–'}</dd>
              <dt class="flex items-center gap-1 text-muted-foreground">{t('webseiten.health')}<InfoHint text={t('webseiten.healthHint')} /></dt>
              <dd>
                {#if site.health.good != null}
                  {t('webseiten.healthCounts', { critical: site.health.critical ?? 0, recommended: site.health.recommended ?? 0, good: site.health.good ?? 0 })}
                {:else}–{/if}
              </dd>
              <dt class="text-muted-foreground">{t('webseiten.field.checked')}</dt>
              <dd>{time(site.wordpress_checked_at)}</dd>
            </dl>
            {#if groups.length}
              <div class="space-y-3 rounded-md border bg-muted/40 p-3">
                {#each groups as group (group.key)}
                  <div class="space-y-1">
                    <p class="text-xs font-medium text-muted-foreground">{t(group.label)}</p>
                    <ul class="space-y-0.5 text-sm">
                      {#each group.items as item (item.name)}
                        <li class="flex justify-between gap-3">
                          <span class="min-w-0 truncate">{item.name}</span>
                          <span class="shrink-0 tabular-nums text-muted-foreground">{item.version} → <span class="font-medium text-foreground">{item.new_version}</span></span>
                        </li>
                      {/each}
                    </ul>
                  </div>
                {/each}
              </div>
            {:else if site.wordpress_checked_at && !site.wordpress_error}
              <p class="text-sm text-muted-foreground">{t('webseiten.updates.none')}</p>
            {/if}
          </section>
        {/if}
      </div>

      <!-- Besucherzahlen und Verbinden nur mit den Rechten aus Einstellungen → Gruppen. -->
      {#if !$currentUser?.rights?.includes('webseiten.analytics')}
        <!-- ohne Recht keine Zahlen -->
      {:else if site.umami_connection_id && site.umami_website_id}
        <VisitorsSection siteId={site.id} />
      {:else if $currentUser?.rights?.includes('webseiten.connect')}
        <section class="space-y-4 rounded-lg border border-dashed bg-card p-4 sm:p-5">
          <h2 class="flex items-center gap-1 text-sm font-medium">{t('webseiten.visitors.title')}<InfoHint text={t('webseiten.visitors.setupHint')} /></h2>
          <Button variant="outline" onclick={() => (editing = true)}>{t('webseiten.visitors.connect')}</Button>
        </section>
      {/if}

      {#if site.notes}
        <section class="space-y-4 rounded-lg border bg-card p-4 sm:p-5">
          <h2 class="text-sm font-medium">{t('webseiten.field.notes')}</h2>
          <p class="whitespace-pre-line text-sm">{site.notes}</p>
        </section>
      {/if}
    </div>
  {/if}
</PageShell>

{#if site}
  <SiteSheet bind:open={editing} title={t('webseiten.edit')} values={site} onsave={save} />
{/if}
