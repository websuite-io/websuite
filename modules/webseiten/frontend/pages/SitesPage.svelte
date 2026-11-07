<script lang="ts">
  import { safeWebUrl } from '#core/design/safeHref.ts';
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { requireUser } from '#core/auth/auth.ts';
  import PageShell from '#core/shell/PageShell.svelte';
  import DataTable from '#core/design/data-table/DataTable.svelte';
  import type { TableConfig, TableState } from '#core/design/data-table/dataTable.ts';
  import Hint from '#core/design/Hint.svelte';
  import { Button } from '#core/design/ui/button/index.ts';
  import { TONE_TEXT, formatDelta, tone } from '#core/design/ui/stat/index.ts';
  import { t, language } from '#core/i18n/i18n.svelte.ts';
  import { Download, Plus } from '@lucide/svelte';
  import { toast } from 'svelte-sonner';
  import SiteSheet from '../components/SiteSheet.svelte';
  import StatusDot from '../components/StatusDot.svelte';
  import { PLUGIN_URL, checkNow, createSite, loadAllSites, loadSitePage } from '../lib/api';
  import { CERT_WARN_DAYS, STATUSES, certDays, change, summarize } from '../lib/status';
  import type { Site } from '../types';

  /** Alle Seiten mit ihrem Stand - dieselbe Datentabelle wie im CRM, gefiltert am Server. */

  let creating = $state(false);

  onMount(async () => {
    if (!(await requireUser())) return;
    warnOnce(await loadAllSites().catch(() => []));
  });

  /** Ausgefallene Seiten und ablaufende Zertifikate einmal je Sitzung als Toast. */
  function warnOnce(sites: Site[]) {
    const { down, certSoon } = summarize(sites);
    if (!down && !certSoon) return;
    try {
      if (sessionStorage.getItem('webseiten.warned')) return;
      sessionStorage.setItem('webseiten.warned', '1');
    } catch {
      /* ohne Speicher eben jedes Mal */
    }
    if (down) toast.warning(t('webseiten.toast.down', { count: down }));
    if (certSoon) toast.warning(t('webseiten.toast.certSoon', { count: certSoon, days: CERT_WARN_DAYS }));
  }

  let config = $derived<TableConfig>({
    filters: [
      { kind: 'choice', key: 'status', label: t('webseiten.field.status'), column: 'status', options: STATUSES.map((s) => ({ value: s.value, label: t(s.labelKey) })) },
      { kind: 'number', key: 'updates', label: t('webseiten.field.updates'), column: 'updates_count' },
      { kind: 'date', key: 'zertifikat', label: t('webseiten.field.cert'), column: 'cert_expires_at' }
    ],
    sortable: ['name', 'status', 'response_ms', 'cert_expires_at', 'updates_count', 'checked_at', 'visitors_today', 'visitors_7d'],
    defaultSort: { column: 'name', ascending: true },
    pageSize: 50
  });

  let columns = $derived([
    { id: 'status', label: t('webseiten.field.status'), sort: 'status', class: 'w-10' },
    { id: 'name', label: t('webseiten.field.name'), sort: 'name', class: 'font-medium' },
    { id: 'url', label: t('webseiten.field.url') },
    { id: 'response', label: t('webseiten.field.response'), sort: 'response_ms', class: 'tabular-nums' },
    { id: 'cert', label: t('webseiten.field.cert'), sort: 'cert_expires_at' },
    { id: 'wordpress', label: t('webseiten.field.wordpress') },
    { id: 'updates', label: t('webseiten.field.updates'), sort: 'updates_count', class: 'tabular-nums' },
    { id: 'today', label: t('webseiten.field.visitorsToday'), sort: 'visitors_today', class: 'tabular-nums' },
    { id: 'week', label: t('webseiten.field.visitors7d'), sort: 'visitors_7d', class: 'tabular-nums' },
    { id: 'checked', label: t('webseiten.field.checked'), sort: 'checked_at' }
  ]);

  const load = (state: TableState) => loadSitePage(state, config);

  async function save(values: Partial<Site>) {
    const site = await createSite(values);
    toast.success(t('webseiten.created', { name: site.name }));
    // Gleich prüfen - sonst stünde die neue Seite bis zur nächsten Runde grau da.
    await checkNow(site.id).catch(() => undefined);
    goto(`/webseiten/seite/${site.id}`);
  }

  const host = (url: string) => url.replace(/^https?:\/\//, '');
</script>

<PageShell>
  <DataTable
    title={t('webseiten.title')}
    {config}
    {columns}
    {load}
    key={(site: Site) => site.id}
    storageKey="webseiten"
    defaultHidden={['checked']}
    searchPlaceholder={t('webseiten.search')}
    onrowclick={(site: Site) => goto(`/webseiten/seite/${site.id}`)}
  >
    {#snippet actions()}
      <Hint text={t('webseiten.plugin.download')}>
        <Button variant="ghost" size="icon" href={PLUGIN_URL} download aria-label={t('webseiten.plugin.download')}><Download size={16} /></Button>
      </Hint>
      <Button onclick={() => (creating = true)}><Plus size={16} class="mr-1" />{t('webseiten.create')}</Button>
    {/snippet}
    {#snippet cell(site: Site, column: string)}
      {#if column === 'status'}<StatusDot {site} />
      {:else if column === 'name'}{site.name}
      {:else if column === 'url'}
        <a href={safeWebUrl(site.url)} target="_blank" rel="noopener noreferrer" class="text-muted-foreground hover:underline" onclick={(e) => e.stopPropagation()}>{host(site.url)}</a>
      {:else if column === 'response'}{site.response_ms != null ? `${site.response_ms} ms` : '–'}
      {:else if column === 'cert'}
        {@const days = certDays(site)}
        {#if days === null}–
        {:else}
          <span class={days < CERT_WARN_DAYS ? 'font-medium text-destructive' : ''}>
            {days < 0 ? t('webseiten.cert.expired') : t('webseiten.cert.days', { count: days })}
          </span>
        {/if}
      {:else if column === 'wordpress'}
        {#if site.wordpress_error}<span class="text-destructive" title={site.wordpress_error}>{t('webseiten.wordpress.failed')}</span>
        {:else}{site.wp_version || '–'}{/if}
      {:else if column === 'updates'}
        {#if site.updates_count}<span class="font-medium text-warning-subtle-foreground">{site.updates_count}</span>{:else if site.wordpress_checked_at}0{:else}–{/if}
      {:else if column === 'today'}{site.visitors_today ?? '–'}
      {:else if column === 'week'}
        {#if site.visitors_7d == null}–
        {:else}
          {@const delta = change(site.visitors_7d, site.visitors_prev_7d)}
          {site.visitors_7d}
          {#if delta !== null}
            <span class="text-xs tabular-nums {TONE_TEXT[tone(delta)]}" title={t('webseiten.visitors.comparedWeek')}>
              {formatDelta(delta, language.locale)}
            </span>
          {/if}
        {/if}
      {:else if column === 'checked'}{site.checked_at ? new Date(site.checked_at).toLocaleString(language.locale) : '–'}
      {/if}
    {/snippet}
  </DataTable>
</PageShell>

<SiteSheet bind:open={creating} title={t('webseiten.create')} onsave={save} />
